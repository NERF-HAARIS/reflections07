import json
import re
import uuid
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm_router import (
    extract_text_content,
    get_embeddings_model,
    get_llm_with_fallback,
)
from app.core.voice import (
    VOICE_CONSTITUTION,
    EvidenceStrength,
    QAMemorandumDraft,
    sanitize_editorial_text,
)
from app.models.evidence import EvidenceAtom, MonthlyTelemetry
from app.models.output import Story, YearPlan
from app.models.reckoning import Finding, FindingRevision, QAMessage


# ----------------------------------------------------------------------
# 1. Dialectical Challenge Graph
# ----------------------------------------------------------------------
class ChallengeDecision(BaseModel):
    outcome: Literal["REVISED", "HELD_GROUND"]
    assistant_response: str
    new_thesis: str


class ChallengeState(TypedDict):
    finding_kind: str
    finding_title: str
    current_thesis: str
    cited_context: str
    telemetry_context: str
    user_challenge: str
    outcome: str
    assistant_response: str
    new_thesis: str


async def _evaluate_challenge_node(state: ChallengeState) -> dict:
    prompt = f"""{VOICE_CONSTITUTION}

TASK:
Evaluate the user's challenge to an existing Finding in their annual ledger.
Rules:
1. If the user supplies genuine off-record context that reframes the interpretation without contradicting hard calendar/numeric atoms, choose outcome "REVISED" and write a clear, calm updated `new_thesis` incorporating their context alongside the cited [EV-XXX] atoms.
2. If the user's pushback directly contradicts hard evidence in the cited atoms or monthly telemetry (for example, claiming a month was calm when 114 calendar hours and 3 after-hours blocks are recorded), choose outcome "HELD_GROUND", keep `new_thesis` identical to the current thesis, and write a respectful, non-defensive `assistant_response` citing the exact [EV-XXX] atoms.

FINDING ({state['finding_kind']}): {state['finding_title']}
CURRENT THESIS: {state['current_thesis']}

CITED EVIDENCE ATOMS:
{state['cited_context']}

TELEMETRY CONTEXT:
{state['telemetry_context']}

USER CHALLENGE:
{state['user_challenge']}

Return ONLY valid JSON:
{{
  "outcome": "REVISED | HELD_GROUND",
  "assistant_response": "Calm response explaining why the thesis was revised or why the record holds ground.",
  "new_thesis": "Updated thesis if REVISED, or exact current thesis if HELD_GROUND."
}}
"""
    llm = get_llm_with_fallback("prose_dialectic", temperature=0.2)
    resp = await llm.ainvoke(prompt)
    raw = extract_text_content(resp.content)

    outcome = "HELD_GROUND"
    assistant_response = "The cited record remains unchanged pending additional off-record evidence."
    new_thesis = state["current_thesis"]

    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        try:
            decision = ChallengeDecision.model_validate_json(json_match.group(0))
            outcome = decision.outcome
            assistant_response = sanitize_editorial_text(decision.assistant_response)
            if outcome == "REVISED" and decision.new_thesis.strip():
                new_thesis = sanitize_editorial_text(decision.new_thesis.strip())
        except Exception:
            try:
                raw_obj = json.loads(json_match.group(0))
                if raw_obj.get("outcome") in {"REVISED", "HELD_GROUND"}:
                    outcome = raw_obj["outcome"]
                if raw_obj.get("assistant_response"):
                    assistant_response = sanitize_editorial_text(str(raw_obj["assistant_response"]))
                if outcome == "REVISED" and raw_obj.get("new_thesis"):
                    new_thesis = sanitize_editorial_text(str(raw_obj["new_thesis"]))
            except Exception:
                pass

    return {
        "outcome": outcome,
        "assistant_response": assistant_response,
        "new_thesis": new_thesis,
    }


def _build_challenge_graph():
    builder = StateGraph(ChallengeState)
    builder.add_node("evaluate", _evaluate_challenge_node)
    builder.add_edge(START, "evaluate")
    builder.add_edge("evaluate", END)
    return builder.compile()


_CHALLENGE_GRAPH = _build_challenge_graph()


async def run_dialectical_challenge(
    db: AsyncSession,
    finding: Finding,
    user_challenge: str,
) -> tuple[Finding, FindingRevision]:
    """Run dialectical pushback evaluation and update finding/revisions/stale flags."""
    cited_codes = list(finding.cited_atom_ids or [])
    atoms_rows = (
        await db.execute(
            select(EvidenceAtom).where(
                EvidenceAtom.workspace_id == finding.workspace_id,
                EvidenceAtom.ref_code.in_(cited_codes or ["__NONE__"]),
            )
        )
    ).scalars().all()

    tel_rows = (
        await db.execute(
            select(MonthlyTelemetry)
            .where(MonthlyTelemetry.workspace_id == finding.workspace_id)
            .order_by(MonthlyTelemetry.month_key.asc())
        )
    ).scalars().all()

    cited_context = "\n".join(
        f"[{a.ref_code}] ({a.month_key} · {a.modality}): {a.content}"
        for a in atoms_rows
    ) or "No specific atoms cited."
    telemetry_context = "\n".join(
        f"- {m.month_key}: atoms={m.total_atoms}, narratives={m.narrative_count}, "
        f"meeting_hours={m.meeting_hours}, after_hours={m.after_hours_events}, silence_days={m.silence_gap_days}"
        for m in tel_rows
    )

    state: ChallengeState = {
        "finding_kind": finding.kind,
        "finding_title": finding.title,
        "current_thesis": finding.thesis,
        "cited_context": cited_context,
        "telemetry_context": telemetry_context,
        "user_challenge": user_challenge.strip(),
        "outcome": "HELD_GROUND",
        "assistant_response": "",
        "new_thesis": finding.thesis,
    }

    res = await _CHALLENGE_GRAPH.ainvoke(state)
    outcome = res["outcome"]
    previous_thesis = finding.thesis
    new_thesis = res["new_thesis"] if outcome == "REVISED" else previous_thesis
    next_version = finding.version + 1 if outcome == "REVISED" else finding.version

    revision = FindingRevision(
        finding_id=finding.id,
        version=next_version,
        user_challenge=user_challenge.strip(),
        assistant_response=res["assistant_response"],
        previous_thesis=previous_thesis,
        new_thesis=new_thesis,
        outcome=outcome,
    )
    db.add(revision)

    if outcome == "REVISED":
        finding.thesis = new_thesis
        finding.version = next_version
        finding.status = "REVISED"
        await db.execute(
            update(YearPlan).where(YearPlan.workspace_id == finding.workspace_id).values(is_stale=True)
        )
        await db.execute(
            update(Story).where(Story.workspace_id == finding.workspace_id).values(is_stale=True)
        )
    else:
        finding.status = "CHALLENGED"

    await db.commit()
    await db.refresh(finding)
    await db.refresh(revision)
    return finding, revision


# ----------------------------------------------------------------------
# 2. Hybrid SQL / pgvector Q&A ("Ask the Record") Graph
# ----------------------------------------------------------------------
class QAState(TypedDict):
    question: str
    telemetry_context: str
    retrieved_atoms_context: str
    valid_ref_codes: list[str]
    thin_months: list[str]
    conclusion: str
    reasoning: str
    citations: list[str]
    evidence_strength: EvidenceStrength
    epistemic_caveat: str


async def _memorandum_qa_node(state: QAState) -> dict:
    prompt = f"""{VOICE_CONSTITUTION}

TASK:
Answer the user's question about their year in the style of a concise editorial Memorandum:
- Conclusion first (1-2 direct sentences).
- Concise reasoning grounded in monthly telemetry and cited [EV-XXX] atoms.
- Explicit `evidence_strength` ("STRONG" | "MODERATE" | "THIN") and `epistemic_caveat` stating plainly what the record cannot prove (especially for thin months: {', '.join(state['thin_months']) or 'none'}).

MONTHLY TELEMETRY (SQL ROLLUP):
{state['telemetry_context']}

RETRIEVED EVIDENCE ATOMS (cite ONLY from these [EV-XXX] IDs):
{state['retrieved_atoms_context']}

USER QUESTION:
{state['question']}

Return ONLY valid JSON:
{{
  "conclusion": "Direct 1-2 sentence conclusion.",
  "reasoning": "Concise evidence-grounded reasoning citing [EV-XXX] inline.",
  "citations": ["EV-001", "EV-002"],
  "evidence_strength": "STRONG | MODERATE | THIN",
  "epistemic_caveat": "Plain admission of missing data or limitations."
}}
"""
    llm = get_llm_with_fallback("long_context", temperature=0.2)
    resp = await llm.ainvoke(prompt)
    raw = extract_text_content(resp.content)

    valid_refs = set(state["valid_ref_codes"])
    conclusion = "The available record provides partial evidence for this question."
    reasoning = raw
    citations: list[str] = []
    strength: EvidenceStrength = "MODERATE"
    caveat = "Record coverage varies across months."

    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        try:
            draft = QAMemorandumDraft.model_validate_json(json_match.group(0))
            conclusion = sanitize_editorial_text(draft.conclusion)
            reasoning = sanitize_editorial_text(draft.reasoning)
            citations = [c.strip().upper() for c in draft.citations if c.strip().upper() in valid_refs]
            strength = draft.evidence_strength
            caveat = sanitize_editorial_text(draft.epistemic_caveat)
        except Exception:
            try:
                obj = json.loads(json_match.group(0))
                conclusion = sanitize_editorial_text(str(obj.get("conclusion", conclusion)))
                reasoning = sanitize_editorial_text(str(obj.get("reasoning", reasoning)))
                citations = [
                    str(c).strip().upper()
                    for c in (obj.get("citations") or [])
                    if str(c).strip().upper() in valid_refs
                ]
                s_val = str(obj.get("evidence_strength", "MODERATE")).upper()
                if s_val in {"STRONG", "MODERATE", "THIN"}:
                    strength = s_val  # type: ignore[assignment]
                caveat = sanitize_editorial_text(str(obj.get("epistemic_caveat", caveat)))
            except Exception:
                pass

    if not citations:
        # Also detect any [EV-XXX] mentioned inline in reasoning
        found_refs = re.findall(r"\bEV-\d+\b", f"{conclusion} {reasoning}", flags=re.IGNORECASE)
        citations = [r.upper() for r in dict.fromkeys(found_refs) if r.upper() in valid_refs]

    if len(citations) < 2 and strength == "STRONG":
        strength = "MODERATE"

    return {
        "conclusion": conclusion,
        "reasoning": reasoning,
        "citations": list(dict.fromkeys(citations)),
        "evidence_strength": strength,
        "epistemic_caveat": caveat,
    }


def _build_qa_graph():
    builder = StateGraph(QAState)
    builder.add_node("memorandum", _memorandum_qa_node)
    builder.add_edge(START, "memorandum")
    builder.add_edge("memorandum", END)
    return builder.compile()


_QA_GRAPH = _build_qa_graph()


async def run_hybrid_qa(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    question: str,
) -> tuple[QAMessage, QAMessage]:
    """Run deterministic telemetry SQL + pgvector similarity search + Memorandum synthesis."""
    tel_rows = (
        await db.execute(
            select(MonthlyTelemetry)
            .where(MonthlyTelemetry.workspace_id == workspace_id)
            .order_by(MonthlyTelemetry.month_key.asc())
        )
    ).scalars().all()

    # Hybrid retrieval: try pgvector cosine distance first
    retrieved_atoms: list[EvidenceAtom] = []
    try:
        embed_model = get_embeddings_model()
        q_vec = await embed_model.aembed_query(question)
        vec_rows = (
            await db.execute(
                select(EvidenceAtom)
                .where(
                    EvidenceAtom.workspace_id == workspace_id,
                    EvidenceAtom.embedding.is_not(None),
                )
                .order_by(EvidenceAtom.embedding.cosine_distance(q_vec))
                .limit(14)
            )
        ).scalars().all()
        retrieved_atoms.extend(vec_rows)
    except Exception as exc:
        print(f"[qa] pgvector query fallback ({type(exc).__name__}: {exc})")

    # Keyword + high-signal fallback/complement if vector returned fewer than 10
    if len(retrieved_atoms) < 10:
        all_atoms = (
            await db.execute(
                select(EvidenceAtom)
                .where(EvidenceAtom.workspace_id == workspace_id)
                .order_by(EvidenceAtom.occurred_at.asc().nullslast())
            )
        ).scalars().all()
        existing_ids = {a.id for a in retrieved_atoms}
        q_tokens = {t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", question)}
        scored = []
        for a in all_atoms:
            if a.id in existing_ids:
                continue
            overlap = sum(1 for tok in q_tokens if tok in a.content.lower() or tok in a.month_key.lower())
            scored.append((overlap, a))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        for _, atom in scored[: 14 - len(retrieved_atoms)]:
            retrieved_atoms.append(atom)

    thin_months = [m.month_key for m in tel_rows if m.is_thin_evidence]
    telemetry_context = "\n".join(
        f"- {m.month_key}: total_atoms={m.total_atoms}, narratives={m.narrative_count}, "
        f"meeting_hours={m.meeting_hours}, after_hours={m.after_hours_events}, "
        f"spend={m.total_spend}, silence_gap_days={m.silence_gap_days}, thin={m.is_thin_evidence}"
        for m in tel_rows
    ) or "No monthly telemetry."

    atoms_context = "\n".join(
        f"[{a.ref_code}] ({a.month_key} · {a.modality}): {a.content}"
        for a in retrieved_atoms
    ) or "No evidence atoms available."

    state: QAState = {
        "question": question.strip(),
        "telemetry_context": telemetry_context,
        "retrieved_atoms_context": atoms_context,
        "valid_ref_codes": [a.ref_code for a in retrieved_atoms],
        "thin_months": thin_months,
        "conclusion": "",
        "reasoning": "",
        "citations": [],
        "evidence_strength": "MODERATE",
        "epistemic_caveat": "",
    }

    res = await _QA_GRAPH.ainvoke(state)
    formatted_content = f"Conclusion: {res['conclusion']}\n\nReasoning: {res['reasoning']}"

    user_msg = QAMessage(
        workspace_id=workspace_id,
        role="USER",
        content=question.strip(),
        citations=[],
    )
    assistant_msg = QAMessage(
        workspace_id=workspace_id,
        role="ASSISTANT",
        content=formatted_content,
        citations=res["citations"],
        evidence_strength=res["evidence_strength"],
        epistemic_caveat=res["epistemic_caveat"],
    )
    db.add_all([user_msg, assistant_msg])
    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(assistant_msg)
    return user_msg, assistant_msg
