import json
import re
import uuid
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm_router import extract_text_content, get_llm_with_fallback
from app.core.voice import VOICE_CONSTITUTION, FindingDraft, sanitize_editorial_text
from app.models.evidence import EvidenceAtom, MonthlyTelemetry
from app.models.reckoning import Finding


class ReckoningGraphOutput(BaseModel):
    findings: list[FindingDraft] = Field(default_factory=list)


class ReckoningState(TypedDict):
    workspace_title: str
    workspace_mode: str
    year: int
    telemetry_summary: str
    atoms_context: str
    valid_ref_codes: list[str]
    private_ref_codes: list[str]
    thin_months: list[str]
    raw_findings: list[dict]
    verified_findings: list[dict]


async def _synthesize_findings_node(state: ReckoningState) -> dict:
    prompt = f"""{VOICE_CONSTITUTION}

TASK:
Analyze the annual record for workspace "{state['workspace_title']}" ({state['workspace_mode']}, {state['year']}).
Produce 6 to 8 high-signal findings grounded strictly in the telemetry and evidence atoms below:
- 2 to 3 PATTERN findings
- 1 to 2 TURNING_POINT findings
- 2 to 3 BLIND_SPOT findings (explicitly address silence gaps, calendar/journal contradictions, or thin months)

12-MONTH TELEMETRY SUMMARY:
{state['telemetry_summary']}

EVIDENCE ATOMS (cite exact [EV-XXX] IDs):
{state['atoms_context']}

OUTPUT FORMAT:
Return ONLY valid JSON matching:
{{
  "findings": [
    {{
      "kind": "PATTERN | TURNING_POINT | BLIND_SPOT",
      "title": "Concise archival title",
      "thesis": "One or two calm, specific sentences stating observation before interpretation.",
      "evidence_strength": "STRONG | MODERATE | THIN",
      "epistemic_caveat": "Plain statement of what this record cannot prove or where data is missing.",
      "cited_atom_ids": ["EV-001", "EV-002"]
    }}
  ]
}}
"""
    llm = get_llm_with_fallback("prose_dialectic", temperature=0.2)
    resp = await llm.ainvoke(prompt)
    raw_text = extract_text_content(resp.content)

    parsed_findings: list[dict] = []
    json_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
    if json_match:
        try:
            data = ReckoningGraphOutput.model_validate_json(json_match.group(0))
            parsed_findings = [f.model_dump() for f in data.findings]
        except Exception:
            try:
                raw_obj = json.loads(json_match.group(0))
                if isinstance(raw_obj.get("findings"), list):
                    parsed_findings = raw_obj["findings"]
            except Exception:
                parsed_findings = []

    return {"raw_findings": parsed_findings}


def _verify_findings_node(state: ReckoningState) -> dict:
    valid_refs = set(state["valid_ref_codes"])
    private_refs = set(state["private_ref_codes"])
    thin_months = set(state["thin_months"])

    verified: list[dict] = []
    for item in state.get("raw_findings", []):
        kind = str(item.get("kind", "PATTERN")).upper()
        if kind not in {"PATTERN", "TURNING_POINT", "BLIND_SPOT"}:
            kind = "PATTERN"

        raw_cited = [str(c).strip().upper() for c in (item.get("cited_atom_ids") or [])]
        cited = [c for c in dict.fromkeys(raw_cited) if c in valid_refs]

        strength = str(item.get("evidence_strength", "MODERATE")).upper()
        if strength not in {"STRONG", "MODERATE", "THIN"}:
            strength = "MODERATE"

        # Enforce epistemic honesty if fewer than 2 valid citations or if finding primarily touches thin months
        if len(cited) < 2:
            strength = "THIN"

        title = sanitize_editorial_text(str(item.get("title", "Untitled Observation"))[:240])
        thesis = sanitize_editorial_text(str(item.get("thesis", "")).strip())
        caveat = sanitize_editorial_text(
            str(item.get("epistemic_caveat", "Record coverage is partial.")).strip()
        )
        if not thesis:
            continue

        # Append thin-month note if empty caveat
        if strength == "THIN" and "thin" not in caveat.lower() and thin_months:
            caveat = f"{caveat} (Sparse record warning: months with <3 atoms include {', '.join(sorted(thin_months)[:3])}.)"

        verified.append(
            {
                "kind": kind,
                "title": title,
                "thesis": thesis,
                "evidence_strength": strength,
                "epistemic_caveat": caveat,
                "cited_atom_ids": cited,
                "contains_private_evidence": bool(set(cited) & private_refs),
            }
        )

    return {"verified_findings": verified}


def _build_reckoning_graph():
    builder = StateGraph(ReckoningState)
    builder.add_node("synthesize", _synthesize_findings_node)
    builder.add_node("verify", _verify_findings_node)
    builder.add_edge(START, "synthesize")
    builder.add_edge("synthesize", "verify")
    builder.add_edge("verify", END)
    return builder.compile()


_RECKONING_GRAPH = _build_reckoning_graph()


async def run_reckoning_pipeline(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    workspace_title: str,
    workspace_mode: str,
    year: int,
) -> list[Finding]:
    """Load telemetry + evidence atoms, execute LangGraph synthesis + deterministic verification, and persist findings."""
    tel_rows = (
        await db.execute(
            select(MonthlyTelemetry)
            .where(MonthlyTelemetry.workspace_id == workspace_id)
            .order_by(MonthlyTelemetry.month_key.asc())
        )
    ).scalars().all()

    atom_rows = (
        await db.execute(
            select(EvidenceAtom)
            .where(EvidenceAtom.workspace_id == workspace_id)
            .order_by(EvidenceAtom.occurred_at.asc().nullslast(), EvidenceAtom.ref_code.asc())
        )
    ).scalars().all()

    if not atom_rows:
        raise ValueError("Cannot run reckoning on an empty ledger. Upload sources or paste notes first.")

    telemetry_lines = []
    thin_months = []
    for m in tel_rows:
        if m.is_thin_evidence:
            thin_months.append(m.month_key)
        telemetry_lines.append(
            f"- {m.month_key}: total_atoms={m.total_atoms}, narratives={m.narrative_count}, "
            f"meeting_hours={m.meeting_hours}, after_hours={m.after_hours_events}, "
            f"spend={m.total_spend}, silence_gap_days={m.silence_gap_days}, thin={m.is_thin_evidence}"
        )

    # Keep prompt compact for Groq 8K TPM cap: top ~45 representative atoms
    sampled_atoms = atom_rows[:45]
    atoms_lines = []
    for a in sampled_atoms:
        priv_tag = " [PRIVATE]" if a.is_private else ""
        atoms_lines.append(
            f"[{a.ref_code}] ({a.month_key} · {a.modality}{priv_tag}): {a.content[:280]}"
        )

    state: ReckoningState = {
        "workspace_title": workspace_title,
        "workspace_mode": workspace_mode,
        "year": year,
        "telemetry_summary": "\n".join(telemetry_lines) or "No monthly telemetry.",
        "atoms_context": "\n".join(atoms_lines),
        "valid_ref_codes": [a.ref_code for a in atom_rows],
        "private_ref_codes": [a.ref_code for a in atom_rows if a.is_private],
        "thin_months": thin_months,
        "raw_findings": [],
        "verified_findings": [],
    }

    result = await _RECKONING_GRAPH.ainvoke(state)
    verified = result.get("verified_findings", [])
    if not verified:
        raise RuntimeError("Reckoning synthesis returned no valid grounded findings.")

    # Replace existing findings cleanly
    await db.execute(delete(Finding).where(Finding.workspace_id == workspace_id))
    await db.flush()

    created: list[Finding] = []
    for item in verified:
        finding = Finding(
            workspace_id=workspace_id,
            kind=item["kind"],
            title=item["title"],
            thesis=item["thesis"],
            evidence_strength=item["evidence_strength"],
            epistemic_caveat=item["epistemic_caveat"],
            cited_atom_ids=item["cited_atom_ids"],
            status="PROPOSED",
            version=1,
            contains_private_evidence=item["contains_private_evidence"],
        )
        db.add(finding)
        created.append(finding)

    await db.commit()
    for f in created:
        await db.refresh(f)
    return created
