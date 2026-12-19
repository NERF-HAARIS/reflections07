import json
import re
import uuid
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm_router import extract_text_content, get_llm_with_fallback
from app.core.voice import VOICE_CONSTITUTION, sanitize_editorial_text
from app.models.evidence import EvidenceAtom, MonthlyTelemetry, Source
from app.models.output import Story, YearPlan
from app.models.reckoning import Finding
from app.models.workspace import Workspace
from app.services.privacy import audit_generated_story


# ----------------------------------------------------------------------
# 1. Year-Ahead Plan Graph
# ----------------------------------------------------------------------
class PlanCommitmentItem(BaseModel):
    text: str
    finding_title: str
    finding_id: str | None = None


class PlanCommitments(BaseModel):
    keep: list[PlanCommitmentItem] = Field(default_factory=list)
    stop: list[PlanCommitmentItem] = Field(default_factory=list)
    change: list[PlanCommitmentItem] = Field(default_factory=list)


class PlanGuardrail(BaseModel):
    metric: str
    threshold: str
    trigger_action: str


class FirstDecisiveMove(BaseModel):
    action: str
    grounded_in: str
    due_by: str
    committed: bool = False


class YearPlanDraft(BaseModel):
    commitments: PlanCommitments
    guardrails: list[PlanGuardrail] = Field(default_factory=list)
    first_decisive_move: FirstDecisiveMove


class PlanState(TypedDict):
    workspace_title: str
    workspace_mode: str
    year: int
    findings_context: str
    telemetry_context: str
    plan_json: dict


async def _generate_plan_node(state: PlanState) -> dict:
    prompt = f"""{VOICE_CONSTITUTION}

TASK:
Turn the accepted and revised findings for "{state['workspace_title']}" ({state['workspace_mode']}, {state['year']})
into a realistic, anti-resolution Year-Ahead Plan for {state['year'] + 1}.
Rules:
1. Keep / Stop / Change commitments must each link directly to an observed Finding title.
2. Guardrails must specify concrete historical thresholds (e.g., meeting hours/week or silence gap days) and a trigger action.
3. `first_decisive_move` must be ONE specific, calendar-grounded action to take first.

FINDINGS:
{state['findings_context']}

TELEMETRY:
{state['telemetry_context']}

Return ONLY valid JSON:
{{
  "commitments": {{
    "keep": [{{"text": "...", "finding_title": "..."}}],
    "stop": [{{"text": "...", "finding_title": "..."}}],
    "change": [{{"text": "...", "finding_title": "..."}}]
  }},
  "guardrails": [
    {{"metric": "...", "threshold": "...", "trigger_action": "..."}}
  ],
  "first_decisive_move": {{
    "action": "...",
    "grounded_in": "Finding title",
    "due_by": "January 15, {state['year'] + 1}",
    "committed": false
  }}
}}
"""
    llm = get_llm_with_fallback("prose_dialectic", temperature=0.2)
    resp = await llm.ainvoke(prompt)
    raw = extract_text_content(resp.content)

    plan_dict: dict = {}
    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        try:
            draft = YearPlanDraft.model_validate_json(json_match.group(0))
            plan_dict = draft.model_dump()
        except Exception:
            try:
                plan_dict = json.loads(json_match.group(0))
            except Exception:
                plan_dict = {}

    if not plan_dict:
        raise RuntimeError("Could not parse structured Year-Ahead Plan output.")

    return {"plan_json": plan_dict}


def _build_plan_graph():
    builder = StateGraph(PlanState)
    builder.add_node("generate_plan", _generate_plan_node)
    builder.add_edge(START, "generate_plan")
    builder.add_edge("generate_plan", END)
    return builder.compile()


_PLAN_GRAPH = _build_plan_graph()


async def generate_year_plan_pipeline(
    db: AsyncSession,
    workspace: Workspace,
) -> YearPlan:
    findings = (
        await db.execute(
            select(Finding)
            .where(
                Finding.workspace_id == workspace.id,
                Finding.status != "DISMISSED",
            )
            .order_by(Finding.updated_at.desc())
        )
    ).scalars().all()

    if not findings:
        raise ValueError("No active findings found. Run Reckoning synthesis first.")

    tel_rows = (
        await db.execute(
            select(MonthlyTelemetry)
            .where(MonthlyTelemetry.workspace_id == workspace.id)
            .order_by(MonthlyTelemetry.month_key.asc())
        )
    ).scalars().all()

    findings_context = "\n".join(
        f"- [{f.kind} · {f.status} · {f.evidence_strength}] {f.title}: {f.thesis}"
        for f in findings
    )
    telemetry_context = "\n".join(
        f"- {m.month_key}: atoms={m.total_atoms}, meeting_hours={m.meeting_hours}, silence_days={m.silence_gap_days}"
        for m in tel_rows
    )

    res = await _PLAN_GRAPH.ainvoke(
        {
            "workspace_title": workspace.title,
            "workspace_mode": workspace.mode,
            "year": workspace.year,
            "findings_context": findings_context,
            "telemetry_context": telemetry_context,
            "plan_json": {},
        }
    )
    plan_data = res["plan_json"]

    # Link each Keep/Stop/Change commitment back to its originating finding_id in O(1)
    finding_id_by_title = {f.title.strip().lower(): str(f.id) for f in findings}
    commitments = plan_data.get("commitments", {})
    for bucket in ("keep", "stop", "change"):
        for item in commitments.get(bucket, []):
            title_key = str(item.get("finding_title", "")).strip().lower()
            item["finding_id"] = finding_id_by_title.get(title_key)

    existing = (
        await db.execute(select(YearPlan).where(YearPlan.workspace_id == workspace.id))
    ).scalar_one_or_none()

    if existing is None:
        plan = YearPlan(
            workspace_id=workspace.id,
            commitments=plan_data.get("commitments", {}),
            guardrails=plan_data.get("guardrails", []),
            first_decisive_move=plan_data.get("first_decisive_move", {}),
            is_stale=False,
        )
        db.add(plan)
    else:
        existing.commitments = plan_data.get("commitments", {})
        existing.guardrails = plan_data.get("guardrails", [])
        existing.first_decisive_move = plan_data.get("first_decisive_move", {})
        existing.is_stale = False
        plan = existing

    await db.commit()
    await db.refresh(plan)
    return plan


# ----------------------------------------------------------------------
# 2. Privacy-Hardened Annual Monograph Graph (2-Layer Privacy Firewall)
# ----------------------------------------------------------------------
class StoryDraft(BaseModel):
    title: str
    markdown_body: str


class StoryState(TypedDict):
    workspace_title: str
    workspace_mode: str
    year: int
    audience: Literal["PUBLIC", "CLOSE_CIRCLE", "TEAM"]
    safe_findings_context: str
    safe_atoms_context: str
    redacted_terms: list[str]
    title: str
    markdown_body: str


async def _draft_story_node(state: StoryState) -> dict:
    audience_guide = {
        "PUBLIC": "Write for a broad public audience: thoughtful, dignified, zero private or sensitive personal disclosures.",
        "CLOSE_CIRCLE": "Write for trusted friends or close peers: candid, reflective, plainspoken, still strictly omitting locked private material.",
        "TEAM": "Write for engineering or product teammates: focused on shared rituals, turning points, and operational lessons.",
    }[state["audience"]]

    redacted_note = (
        f"NEVER mention or allude to these redacted terms: {', '.join(state['redacted_terms'])}."
        if state["redacted_terms"]
        else "Maintain strict privacy hygiene."
    )

    prompt = f"""{VOICE_CONSTITUTION}

TASK:
Write a printed-essay Annual Monograph for "{state['workspace_title']}" ({state['year']}) for audience "{state['audience']}".
{audience_guide}
{redacted_note}

STYLE:
- 3 to 4 crisp, reflective paragraphs of prose (no bullet checklists, no emojis, no hype, no [EV-XXX] brackets in the essay body).
- Calm, editorial, honest about tradeoffs and quiet stretches.

NON-PRIVATE FINDINGS:
{state['safe_findings_context']}

NON-PRIVATE RECORD HIGHLIGHTS:
{state['safe_atoms_context']}

Return ONLY valid JSON:
{{
  "title": "Short literary essay title",
  "markdown_body": "3-4 paragraphs separated by blank lines."
}}
"""
    llm = get_llm_with_fallback("prose_dialectic", temperature=0.35)
    resp = await llm.ainvoke(prompt)
    raw = extract_text_content(resp.content)

    title = f"{state['year']} in Review"
    body = ""
    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        try:
            draft = StoryDraft.model_validate_json(json_match.group(0))
            title = sanitize_editorial_text(draft.title)[:240]
            body = sanitize_editorial_text(draft.markdown_body)
        except Exception:
            try:
                obj = json.loads(json_match.group(0))
                title = sanitize_editorial_text(str(obj.get("title", title)))[:240]
                body = sanitize_editorial_text(str(obj.get("markdown_body", "")))
            except Exception:
                pass

    if not body:
        body = sanitize_editorial_text(raw)

    return {"title": title, "markdown_body": body}


def _build_story_graph():
    builder = StateGraph(StoryState)
    builder.add_node("draft_story", _draft_story_node)
    builder.add_edge(START, "draft_story")
    builder.add_edge("draft_story", END)
    return builder.compile()


_STORY_GRAPH = _build_story_graph()


def _compile_redacted_patterns(terms: list[str]) -> list[re.Pattern[str]]:
    return [re.compile(re.escape(t.strip()), re.IGNORECASE) for t in terms if t.strip()]


def _scrub_with_patterns(text: str, patterns: list[re.Pattern[str]]) -> str:
    cleaned = text
    for pattern in patterns:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


async def generate_monograph_pipeline(
    db: AsyncSession,
    workspace: Workspace,
    audience: Literal["PUBLIC", "CLOSE_CIRCLE", "TEAM"] = "PUBLIC",
) -> Story:
    """Layer 1 SQL privacy exclusion + LangGraph essay synthesis + Layer 2 Regex Audit."""
    # Layer 1A: Count excluded private sources and private atoms
    priv_sources = (
        await db.execute(
            select(Source).where(
                Source.workspace_id == workspace.id,
                Source.is_private.is_(True),
            )
        )
    ).scalars().all()
    priv_atoms = (
        await db.execute(
            select(EvidenceAtom).where(
                EvidenceAtom.workspace_id == workspace.id,
                EvidenceAtom.is_private.is_(True),
            )
        )
    ).scalars().all()

    # Layer 1B: Strictly fetch ONLY non-private findings and non-private atoms
    safe_findings = (
        await db.execute(
            select(Finding).where(
                Finding.workspace_id == workspace.id,
                Finding.contains_private_evidence.is_(False),
                Finding.status != "DISMISSED",
            )
        )
    ).scalars().all()

    safe_atoms = (
        await db.execute(
            select(EvidenceAtom)
            .where(
                EvidenceAtom.workspace_id == workspace.id,
                EvidenceAtom.is_private.is_(False),
            )
            .order_by(EvidenceAtom.occurred_at.asc().nullslast())
            .limit(35)
        )
    ).scalars().all()

    if not safe_atoms and not safe_findings:
        raise ValueError("No non-private records available to compose a shareable monograph.")

    redacted_terms = list(workspace.redacted_terms or [])
    compiled_patterns = _compile_redacted_patterns(redacted_terms)
    safe_findings_context = "\n".join(
        f"- {f.title}: {_scrub_with_patterns(f.thesis, compiled_patterns)}"
        for f in safe_findings
    ) or "No findings yet."
    safe_atoms_context = "\n".join(
        f"- ({a.month_key}) {_scrub_with_patterns(a.content[:220], compiled_patterns)}"
        for a in safe_atoms
    )

    res = await _STORY_GRAPH.ainvoke(
        {
            "workspace_title": workspace.title,
            "workspace_mode": workspace.mode,
            "year": workspace.year,
            "audience": audience,
            "safe_findings_context": safe_findings_context,
            "safe_atoms_context": safe_atoms_context,
            "redacted_terms": redacted_terms,
            "title": "",
            "markdown_body": "",
        }
    )

    # Layer 2: Post-generation Regex Audit
    audited_body, audit_result = audit_generated_story(
        markdown_body=res["markdown_body"],
        redacted_terms=redacted_terms,
        private_snippets=[a.content for a in priv_atoms],
        excluded_sources=len(priv_sources),
        excluded_atoms=len(priv_atoms),
    )

    existing = (
        await db.execute(select(Story).where(Story.workspace_id == workspace.id))
    ).scalar_one_or_none()

    if existing is None:
        base_slug = re.sub(r"[^a-z0-9]+", "-", workspace.title.lower()).strip("-") or "monograph"
        slug = f"{base_slug}-{str(workspace.id)[:6]}"
        story = Story(
            workspace_id=workspace.id,
            slug=slug,
            audience=audience,
            title=res["title"],
            markdown_body=audited_body,
            is_published=False,
            privacy_audit=audit_result.to_dict(),
            is_stale=False,
        )
        db.add(story)
    else:
        existing.audience = audience
        existing.title = res["title"]
        existing.markdown_body = audited_body
        existing.privacy_audit = audit_result.to_dict()
        existing.is_stale = False
        story = existing

    await db.commit()
    await db.refresh(story)
    return story
