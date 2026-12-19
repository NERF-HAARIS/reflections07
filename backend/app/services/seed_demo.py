import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm_router import get_embeddings_model
from app.core.security import hash_password
from app.db.session import async_session_maker
from app.models.evidence import EvidenceAtom, Source
from app.models.output import Story, YearPlan
from app.models.reckoning import Finding, FindingRevision, QAMessage
from app.models.user import User
from app.models.workspace import Workspace
from app.services.telemetry import recompute_monthly_telemetry


def _dt(month: int, day: int, hour: int = 10) -> datetime:
    return datetime(2026, month, day, hour, 0, tzinfo=timezone.utc)


async def _embed_atoms_best_effort(atoms: list[EvidenceAtom]) -> int:
    """Attempt to populate 768-dim embeddings via gemini-embedding-001; return count embedded."""
    try:
        model = get_embeddings_model()
        texts = [a.content for a in atoms]
        vectors = await model.aembed_documents(texts)
        for atom, vec in zip(atoms, vectors):
            atom.embedding = vec
        return len(vectors)
    except Exception as exc:
        print(f"[seed_demo] Embedding skipped ({type(exc).__name__}: {exc})")
        return 0


async def seed_demo_data(db: AsyncSession) -> dict:
    demo_email = "demo@reflections.app"
    existing = await db.execute(select(User).where(User.email == demo_email))
    user = existing.scalar_one_or_none()

    if user is not None:
        ws_rows = await db.execute(select(Workspace).where(Workspace.user_id == user.id))
        workspaces = ws_rows.scalars().all()
        if workspaces:
            return {
                "status": "already_seeded",
                "user_email": demo_email,
                "workspaces": [w.title for w in workspaces],
            }
    else:
        user = User(
            email=demo_email,
            password_hash=hash_password("reflections-demo-2026"),
            full_name="Jordan Ellis",
        )
        db.add(user)
        await db.flush()

    # ------------------------------------------------------------------
    # WORKSPACE 1: Personal 2026
    # ------------------------------------------------------------------
    personal_ws = Workspace(
        user_id=user.id,
        title="Personal 2026",
        mode="PERSONAL",
        year=2026,
        redacted_terms=["Dr. Patel", "Lexapro", "therapy", "riverview clinic"],
        status="READY",
    )
    db.add(personal_ws)
    await db.flush()

    p_sources = {
        "calendar": Source(
            workspace_id=personal_ws.id,
            filename="calendar_2026.ics",
            source_type="CALENDAR",
            is_private=False,
        ),
        "journal": Source(
            workspace_id=personal_ws.id,
            filename="journal_2026.md",
            source_type="JOURNAL",
            is_private=False,
        ),
        "expenses": Source(
            workspace_id=personal_ws.id,
            filename="expenses_2026.csv",
            source_type="CSV",
            is_private=False,
        ),
        "private_therapy": Source(
            workspace_id=personal_ws.id,
            filename="private_therapy_notes.md",
            source_type="JOURNAL",
            is_private=True,
        ),
        "private_health": Source(
            workspace_id=personal_ws.id,
            filename="personal_health_log.txt",
            source_type="LOG",
            is_private=True,
        ),
    }
    for src in p_sources.values():
        db.add(src)
    await db.flush()

    personal_atom_specs = [
        # Jan
        ("EV-001", "journal", "NARRATIVE", _dt(1, 9), "2026-01", "Set a clear intention for 2026: protect Tuesday and Thursday mornings for deep writing and reduce reactive client syncs.", None, "reflection", {}, False),
        ("EV-002", "calendar", "CALENDAR_EVENT", _dt(1, 14), "2026-01", "Weekly Product Sync & Architecture Review (11.5h logged across week 3).", 11.5, "meetings", {"after_hours": False}, False),
        ("EV-003", "expenses", "QUANTITATIVE_ROW", _dt(1, 20), "2026-01", "Books, studio desk lamp, and annual writing software subscription ($184.00).", 184.0, "software", {"is_spend": True}, False),
        # Feb
        ("EV-004", "journal", "NARRATIVE", _dt(2, 6), "2026-02", "Completed the first major essay draft before noon three days in a row. Energy feels steady when meetings stay under 14 hours.", None, "reflection", {}, False),
        ("EV-005", "calendar", "CALENDAR_EVENT", _dt(2, 18), "2026-02", "Advisory calls and partner check-ins (13.0h total scheduled).", 13.0, "meetings", {"after_hours": False}, False),
        ("EV-006", "expenses", "QUANTITATIVE_ROW", _dt(2, 22), "2026-02", "Co-working pass and train travel ($240.00).", 240.0, "travel", {"is_spend": True}, False),
        # Mar
        ("EV-007", "journal", "NARRATIVE", _dt(3, 12), "2026-03", "Took on a secondary Q2 advisory contract out of caution about cashflow, even though calendar margin was already tightening.", None, "decision", {}, False),
        ("EV-008", "calendar", "CALENDAR_EVENT", _dt(3, 21, 20), "2026-03", "Late evening client alignment call (20:00 UTC) + sprint prep (19.5h total).", 19.5, "meetings", {"after_hours": True}, False),
        ("EV-009", "expenses", "QUANTITATIVE_ROW", _dt(3, 25), "2026-03", "Late-night takeout and rideshares during deadline week ($312.50).", 312.5, "dining", {"is_spend": True}, False),
        # Apr
        ("EV-010", "calendar", "CALENDAR_EVENT", _dt(4, 15, 19), "2026-04", "Q2 advisory check-ins bleeding past 19:00 twice a week (24.0h logged).", 24.0, "meetings", {"after_hours": True}, False),
        ("EV-011", "journal", "NARRATIVE", _dt(4, 24), "2026-04", "Noticed I stopped opening my morning notebook whenever Tuesday syncs shifted to 09:30.", None, "reflection", {}, False),
        ("EV-012", "expenses", "QUANTITATIVE_ROW", _dt(4, 28), "2026-04", "Flight and hotel for client workshop ($680.00).", 680.0, "travel", {"is_spend": True}, False),
        # May (Turning point)
        ("EV-013", "journal", "NARRATIVE", _dt(5, 8), "2026-05", "Closed the Q2 advisory contract three weeks early after admitting it crowded out my core work.", None, "turning_point", {}, False),
        ("EV-014", "calendar", "CALENDAR_EVENT", _dt(5, 19), "2026-05", "Calendar hours dropped sharply after contract handoff (12.0h logged, 0 after-hours).", 12.0, "meetings", {"after_hours": False}, False),
        ("EV-015", "expenses", "QUANTITATIVE_ROW", _dt(5, 27), "2026-05", "Quiet month spending: groceries and local rail ($145.00).", 145.0, "dining", {"is_spend": True}, False),
        # Jun
        ("EV-016", "journal", "NARRATIVE", _dt(6, 5), "2026-06", "Three consecutive weeks of uninterrupted morning builds. Shipped the v1 prototype ahead of schedule.", None, "reflection", {}, False),
        ("EV-017", "calendar", "CALENDAR_EVENT", _dt(6, 16), "2026-06", "Focused design critiques and demo prep (14.5h).", 14.5, "meetings", {"after_hours": False}, False),
        ("EV-018", "expenses", "QUANTITATIVE_ROW", _dt(6, 21), "2026-06", "Hardware monitor upgrade ($420.00).", 420.0, "software", {"is_spend": True}, False),
        # Jul
        ("EV-019", "journal", "NARRATIVE", _dt(7, 11), "2026-07", "Accepted an unplanned leadership interim role for Q3 launch readiness. Telling myself it is temporary.", None, "decision", {}, False),
        ("EV-020", "calendar", "CALENDAR_EVENT", _dt(7, 23, 21), "2026-07", "Cross-timezone triage calls at 21:00 (28.0h logged).", 28.0, "meetings", {"after_hours": True}, False),
        ("EV-021", "expenses", "QUANTITATIVE_ROW", _dt(7, 29), "2026-07", "Cloud tooling and team coffee tab ($295.00).", 295.0, "software", {"is_spend": True}, False),
        # Aug (Highest meeting load + 26-day journal silence + no expense data)
        ("EV-022", "calendar", "CALENDAR_EVENT", _dt(8, 4, 19), "2026-08", "Recurring Tuesday/Thursday syncs + daily standup escalations (38.0h first half of August).", 38.0, "meetings", {"after_hours": True}, False),
        ("EV-023", "calendar", "CALENDAR_EVENT", _dt(8, 18, 20), "2026-08", "Launch war-room and vendor alignment calls (41.0h second half of August).", 41.0, "meetings", {"after_hours": True}, False),
        ("EV-024", "calendar", "CALENDAR_EVENT", _dt(8, 26, 21), "2026-08", "Late August executive debriefs and retrospective prep (35.0h additional).", 35.0, "meetings", {"after_hours": True}, False),
        ("EV-025", "journal", "NARRATIVE", _dt(8, 28), "2026-08", "First journal line in 26 days: exhausted by back-to-back calls, feel like I lost the plot on what I wanted to build.", None, "reflection", {}, False),
        # Sep
        ("EV-026", "journal", "NARRATIVE", _dt(9, 10), "2026-09", "Reclaimed Friday afternoons as no-meeting blocks; energy began recovering by week 3.", None, "reflection", {}, False),
        ("EV-027", "calendar", "CALENDAR_EVENT", _dt(9, 17), "2026-09", "Meeting load normalized after interim handoff (17.5h).", 17.5, "meetings", {"after_hours": False}, False),
        ("EV-028", "expenses", "QUANTITATIVE_ROW", _dt(9, 24), "2026-09", "Weekend cabin reset outside city ($360.00).", 360.0, "travel", {"is_spend": True}, False),
        # Oct
        ("EV-029", "journal", "NARRATIVE", _dt(10, 7), "2026-10", "Published two long-form essays and mentored two peers without over-committing.", None, "reflection", {}, False),
        ("EV-030", "calendar", "CALENDAR_EVENT", _dt(10, 14), "2026-10", "Steady advisory & build cadence (13.5h).", 13.5, "meetings", {"after_hours": False}, False),
        ("EV-031", "expenses", "QUANTITATIVE_ROW", _dt(10, 22), "2026-10", "Conference ticket and train ($275.00).", 275.0, "travel", {"is_spend": True}, False),
        # Nov (Intentionally thin evidence: < 3 atoms)
        ("EV-032", "calendar", "CALENDAR_EVENT", _dt(11, 12), "2026-11", "Light calendar week prior to year-end break (8.0h).", 8.0, "meetings", {"after_hours": False}, False),
        ("EV-033", "expenses", "QUANTITATIVE_ROW", _dt(11, 20), "2026-11", "Annual domain renewals ($96.00).", 96.0, "software", {"is_spend": True}, False),
        # Dec
        ("EV-034", "journal", "NARRATIVE", _dt(12, 4), "2026-12", "Year-end review: best work happened when recurring syncs stayed under 14 hours per week and mornings were protected.", None, "reflection", {}, False),
        ("EV-035", "calendar", "CALENDAR_EVENT", _dt(12, 11), "2026-12", "Closing sprint reviews and 2027 planning (11.0h).", 11.0, "meetings", {"after_hours": False}, False),
        ("EV-036", "expenses", "QUANTITATIVE_ROW", _dt(12, 15), "2026-12", "Year-end team dinner ($190.00).", 190.0, "dining", {"is_spend": True}, False),
        # Private entries (Strictly excluded from public stories)
        ("EV-037", "private_therapy", "NARRATIVE", _dt(8, 22), "2026-08", "Session with Dr. Patel at riverview clinic: discussed anxiety spikes triggered by late-evening vendor escalations and adjusting Lexapro dosage.", None, "private_note", {}, True),
        ("EV-038", "private_health", "NARRATIVE", _dt(4, 19), "2026-04", "Sleep log: averaged 5.2 hours during April after-hours calendar weeks; therapy check-in noted clear correlation.", None, "health", {}, True),
    ]

    p_atoms: list[EvidenceAtom] = []
    for ref_code, src_key, modality, occurred_at, month_key, content, num_val, cat, meta, is_priv in personal_atom_specs:
        src = p_sources[src_key]
        src.atom_count += 1
        atom = EvidenceAtom(
            workspace_id=personal_ws.id,
            source_id=src.id,
            ref_code=ref_code,
            modality=modality,
            occurred_at=occurred_at,
            month_key=month_key,
            content=content,
            numeric_value=num_val,
            category=cat,
            meta=meta,
            is_private=is_priv,
        )
        db.add(atom)
        p_atoms.append(atom)

    await db.flush()
    await _embed_atoms_best_effort(p_atoms)
    await recompute_monthly_telemetry(db, personal_ws.id, year=2026)

    # Personal Findings
    f1 = Finding(
        workspace_id=personal_ws.id,
        kind="BLIND_SPOT",
        title="August Peak Load & Journal Silence",
        thesis="August carried your highest meeting load (114.0 calendar hours and 3 after-hours blocks) alongside a 26-day silence in your journal before a single exhausted entry on August 28.",
        evidence_strength="STRONG",
        epistemic_caveat="No expense CSV rows were recorded in August, so financial stress during that month cannot be confirmed from the record.",
        cited_atom_ids=["EV-022", "EV-023", "EV-024", "EV-025"],
        status="PROPOSED",
        version=1,
        contains_private_evidence=False,
    )
    f2 = Finding(
        workspace_id=personal_ws.id,
        kind="PATTERN",
        title="Creative Output Follows Sub-14h Meeting Weeks",
        thesis="Your sustained creative output (February drafts, June v1 prototype, October essays) occurred exclusively in months where calendar load stayed between 11.5 and 14.5 logged hours per sample block.",
        evidence_strength="STRONG",
        epistemic_caveat="Calendar hours reflect scheduled blocks in calendar_2026.ics and do not capture unscheduled ad-hoc messages.",
        cited_atom_ids=["EV-001", "EV-004", "EV-016", "EV-029", "EV-034"],
        status="ACCEPTED",
        version=1,
        contains_private_evidence=False,
    )
    f3 = Finding(
        workspace_id=personal_ws.id,
        kind="TURNING_POINT",
        title="May Advisory Exit Restored Morning Margin",
        thesis="Closing the Q2 advisory contract early in May immediately eliminated after-hours calendar blocks and preceded your most productive build month in June.",
        evidence_strength="MODERATE",
        epistemic_caveat="Only one journal entry documents the decision directly; causal credit also belongs to reduced Q2 travel.",
        cited_atom_ids=["EV-007", "EV-013", "EV-014", "EV-016"],
        status="PROPOSED",
        version=1,
        contains_private_evidence=False,
    )
    f4 = Finding(
        workspace_id=personal_ws.id,
        kind="BLIND_SPOT",
        title="November Record Is Too Thin to Interpret",
        thesis="November contains only two recorded items (8.0h light calendar and one domain renewal) and zero journal reflections.",
        evidence_strength="THIN",
        epistemic_caveat="With fewer than 3 atoms in November, the record cannot prove whether this reflects genuine rest or unlogged disengagement.",
        cited_atom_ids=["EV-032", "EV-033"],
        status="PROPOSED",
        version=1,
        contains_private_evidence=False,
    )
    f5 = Finding(
        workspace_id=personal_ws.id,
        kind="PATTERN",
        title="Late-Evening Escalations Correlate With Sleep Loss",
        thesis="Private health and clinic logs note sleep dropping to 5.2 hours during April and August weeks with post-19:00 calendar events.",
        evidence_strength="MODERATE",
        epistemic_caveat="Grounded in private sources excluded from public outputs.",
        cited_atom_ids=["EV-010", "EV-037", "EV-038"],
        status="PROPOSED",
        version=1,
        contains_private_evidence=True,
    )
    db.add_all([f1, f2, f3, f4, f5])
    await db.flush()

    db.add(
        QAMessage(
            workspace_id=personal_ws.id,
            role="USER",
            content="Which months drained me most, and why?",
            citations=[],
        )
    )
    db.add(
        QAMessage(
            workspace_id=personal_ws.id,
            role="ASSISTANT",
            content=(
                "Conclusion: August and April imposed the heaviest strain on your attention and margin.\n\n"
                "Reasoning: August logged 114.0 calendar hours with repeated evening escalations [EV-022] [EV-023] [EV-024], "
                "coinciding with a 26-day silence in your journal until an exhaustion note on August 28 [EV-025]. "
                "April similarly combined 24.0h of late advisory calls [EV-010] with interrupted morning writing [EV-011] and workshop travel [EV-012]."
            ),
            citations=["EV-010", "EV-011", "EV-012", "EV-022", "EV-023", "EV-024", "EV-025"],
            evidence_strength="STRONG",
            epistemic_caveat="November has only 2 atoms and August has no expense CSV rows, so spending strain in those months remains unverified.",
        )
    )

    db.add(
        YearPlan(
            workspace_id=personal_ws.id,
            commitments={
                "keep": [
                    {
                        "text": "Protect Tuesday and Thursday mornings (08:00–12:00) as zero-meeting build blocks.",
                        "finding_title": "Creative Output Follows Sub-14h Meeting Weeks",
                        "finding_id": str(f2.id),
                    },
                    {
                        "text": "Maintain Friday afternoon no-meeting recovery windows.",
                        "finding_title": "May Advisory Exit Restored Morning Margin",
                        "finding_id": str(f3.id),
                    },
                ],
                "stop": [
                    {
                        "text": "Stop accepting secondary advisory retainers when primary calendar load exceeds 14h/week.",
                        "finding_title": "August Peak Load & Journal Silence",
                        "finding_id": str(f1.id),
                    },
                ],
                "change": [
                    {
                        "text": "Replace recurring status syncs with async written check-ins whenever silence gaps exceed 7 days.",
                        "finding_title": "August Peak Load & Journal Silence",
                        "finding_id": str(f1.id),
                    },
                ],
            },
            guardrails=[
                {
                    "metric": "Weekly Meeting Load",
                    "threshold": "> 16 hours/week for 2 consecutive weeks",
                    "trigger_action": "Cancel or convert recurring Tuesday/Thursday syncs to async memos.",
                },
                {
                    "metric": "Journal Silence Gap",
                    "threshold": "> 10 days without a reflection entry",
                    "trigger_action": "Run a 10-minute calendar audit before accepting any new commitment.",
                },
            ],
            first_decisive_move={
                "action": "Audit recurring Tuesday/Thursday syncs before January 15 to reclaim 6 hours/week.",
                "grounded_in": "August Peak Load & Journal Silence",
                "due_by": "January 15, 2027",
                "committed": False,
            },
            is_stale=False,
        )
    )

    db.add(
        Story(
            workspace_id=personal_ws.id,
            slug="personal-2026-demo",
            audience="CLOSE_CIRCLE",
            title="A Year Measured in Margin",
            markdown_body=(
                "Looking back across twelve months of calendars, notebooks, and ledgers, the central lesson of 2026 "
                "was not ambition—it was protecting the conditions under which careful work actually happens.\n\n"
                "In February, June, and October, when scheduled syncs stayed modest and mornings remained unfragmented, "
                "major drafts and prototypes moved forward steadily. By contrast, taking on overlapping commitments in April "
                "and August pushed calendar hours past sustainable limits and silenced reflective writing for nearly four weeks.\n\n"
                "The clearest turning point came in May: stepping back from a secondary contract restored quiet mornings within days. "
                "Entering 2027, the objective is simpler—fewer overlapping obligations, explicit meeting-hour guardrails, "
                "and honest attention whenever the notebook goes silent."
            ),
            is_published=True,
            privacy_audit={
                "excluded_sources": 2,
                "excluded_atoms": 2,
                "redacted_terms_blocked": 4,
                "leaks_detected": 0,
            },
            is_stale=False,
        )
    )

    # ------------------------------------------------------------------
    # WORKSPACE 2: Engineering Team 2026
    # ------------------------------------------------------------------
    team_ws = Workspace(
        user_id=user.id,
        title="Engineering Team 2026",
        mode="TEAM",
        year=2026,
        redacted_terms=["Priya PIP", "compensation band"],
        status="READY",
    )
    db.add(team_ws)
    await db.flush()

    t_sources = {
        "calendar": Source(
            workspace_id=team_ws.id,
            filename="team_rituals_2026.ics",
            source_type="CALENDAR",
            is_private=False,
        ),
        "retros": Source(
            workspace_id=team_ws.id,
            filename="engineering_retros_2026.md",
            source_type="RETRO",
            is_private=False,
        ),
        "incidents": Source(
            workspace_id=team_ws.id,
            filename="incident_log_2026.csv",
            source_type="CSV",
            is_private=False,
        ),
        "private_1on1": Source(
            workspace_id=team_ws.id,
            filename="private_1on1_notes.md",
            source_type="JOURNAL",
            is_private=True,
        ),
    }
    for src in t_sources.values():
        db.add(src)
    await db.flush()

    team_atom_specs = [
        ("EV-001", "retros", "NARRATIVE", _dt(1, 28), "2026-01", "Q1 kickoff retro: team agreed to ship bi-weekly releases and limit cross-team dependencies.", None, "retro", {}, False),
        ("EV-002", "calendar", "CALENDAR_EVENT", _dt(2, 14), "2026-02", "Sprint ceremonies and architecture reviews (18.0h/wk team average).", 18.0, "meetings", {"after_hours": False}, False),
        ("EV-003", "incidents", "QUANTITATIVE_ROW", _dt(3, 19), "2026-03", "3 minor staging incidents; 0 customer-facing outages.", 3.0, "incidents", {}, False),
        ("EV-004", "retros", "NARRATIVE", _dt(4, 29), "2026-04", "Q2 retro: PR review queue hit 4 days as standing syncs doubled before platform migration.", None, "retro", {}, False),
        ("EV-005", "calendar", "CALENDAR_EVENT", _dt(5, 20, 20), "2026-05", "Migration war-room and evening hotfix bridges (36.0h logged).", 36.0, "meetings", {"after_hours": True}, False),
        ("EV-006", "incidents", "QUANTITATIVE_ROW", _dt(5, 22), "2026-05", "2 Sev-1 database connection pool incidents during migration.", 2.0, "incidents", {}, False),
        ("EV-007", "retros", "NARRATIVE", _dt(6, 18), "2026-06", "Adopted async RFC reviews and automated canary rollbacks; deploy confidence rebounded.", None, "turning_point", {}, False),
        # July thin evidence (< 3 atoms)
        ("EV-008", "calendar", "CALENDAR_EVENT", _dt(7, 15), "2026-07", "Summer release freeze light syncs (9.0h).", 9.0, "meetings", {"after_hours": False}, False),
        ("EV-009", "retros", "NARRATIVE", _dt(9, 25), "2026-09", "Q3 retro: incident MTTR dropped by 55% after June RFC shift; onboarding docs still lagging.", None, "retro", {}, False),
        ("EV-010", "incidents", "QUANTITATIVE_ROW", _dt(10, 12), "2026-10", "1 minor webhook retry spike; resolved in 18 minutes.", 1.0, "incidents", {}, False),
        ("EV-011", "retros", "NARRATIVE", _dt(12, 10), "2026-12", "Year-end retro: async RFC culture held steady; biggest blind spot remains undocumented deployment runbooks.", None, "retro", {}, False),
        # Private 1:1
        ("EV-012", "private_1on1", "NARRATIVE", _dt(5, 25), "2026-05", "1:1 confidential note regarding Priya PIP check-in and compensation band review.", None, "private_1on1", {}, True),
    ]

    t_atoms: list[EvidenceAtom] = []
    for ref_code, src_key, modality, occurred_at, month_key, content, num_val, cat, meta, is_priv in team_atom_specs:
        src = t_sources[src_key]
        src.atom_count += 1
        atom = EvidenceAtom(
            workspace_id=team_ws.id,
            source_id=src.id,
            ref_code=ref_code,
            modality=modality,
            occurred_at=occurred_at,
            month_key=month_key,
            content=content,
            numeric_value=num_val,
            category=cat,
            meta=meta,
            is_private=is_priv,
        )
        db.add(atom)
        t_atoms.append(atom)

    await db.flush()
    await _embed_atoms_best_effort(t_atoms)
    await recompute_monthly_telemetry(db, team_ws.id, year=2026)

    tf1 = Finding(
        workspace_id=team_ws.id,
        kind="TURNING_POINT",
        title="Async RFC Shift Cut Incident Recovery Time",
        thesis="Moving architecture decisions to written RFCs with canary rollbacks in June ended the May migration war-rooms and preceded a 55% drop in MTTR by Q3.",
        evidence_strength="STRONG",
        epistemic_caveat="Retro notes report MTTR improvement qualitatively; raw pager timestamps are not attached.",
        cited_atom_ids=["EV-005", "EV-006", "EV-007", "EV-009"],
        status="ACCEPTED",
        version=1,
        contains_private_evidence=False,
    )
    tf2 = Finding(
        workspace_id=team_ws.id,
        kind="BLIND_SPOT",
        title="July Freeze Left Zero Retro or Incident Audit Trail",
        thesis="July contains only one calendar record (9.0h) with zero retrospective or incident metrics.",
        evidence_strength="THIN",
        epistemic_caveat="With 1 atom in July, the team record cannot confirm stability during the summer freeze.",
        cited_atom_ids=["EV-008"],
        status="PROPOSED",
        version=1,
        contains_private_evidence=False,
    )
    db.add_all([tf1, tf2])
    await db.flush()

    db.add(
        YearPlan(
            workspace_id=team_ws.id,
            commitments={
                "keep": [{"text": "Keep written RFCs before any schema or infrastructure migration.", "finding_title": "Async RFC Shift Cut Incident Recovery Time", "finding_id": str(tf1.id)}],
                "stop": [{"text": "Stop holding live war-room syncs without pre-written rollback runbooks.", "finding_title": "Async RFC Shift Cut Incident Recovery Time", "finding_id": str(tf1.id)}],
                "change": [{"text": "Pair every release freeze with a lightweight 10-line post-freeze telemetry note.", "finding_title": "July Freeze Left Zero Retro or Incident Audit Trail", "finding_id": str(tf2.id)}],
            },
            guardrails=[
                {
                    "metric": "PR Review Wait Time",
                    "threshold": "> 48 hours median for 2 sprints",
                    "trigger_action": "Pause feature intake for 48h and clear review queue.",
                }
            ],
            first_decisive_move={
                "action": "Standardize deployment runbooks across core services before Q1 freeze.",
                "grounded_in": "Async RFC Shift Cut Incident Recovery Time",
                "due_by": "January 20, 2027",
                "committed": False,
            },
            is_stale=False,
        )
    )

    db.add(
        Story(
            workspace_id=team_ws.id,
            slug="engineering-team-2026-demo",
            audience="TEAM",
            title="2026 Engineering Year in Review",
            markdown_body=(
                "The defining shift for the engineering group in 2026 was trading reactive war-room coordination for written clarity.\n\n"
                "After May's database migration exposed bottlenecks in synchronous handoffs and PR queues, adopting async RFCs "
                "and automated canary rollbacks in June stabilized deployments across Q3 and Q4.\n\n"
                "In 2027, our focus moves to closing documentation gaps around deployment runbooks before adding new services."
            ),
            is_published=True,
            privacy_audit={
                "excluded_sources": 1,
                "excluded_atoms": 1,
                "redacted_terms_blocked": 2,
                "leaks_detected": 0,
            },
            is_stale=False,
        )
    )

    await db.commit()
    return {
        "status": "seeded",
        "user_email": demo_email,
        "workspaces": ["Personal 2026", "Engineering Team 2026"],
    }


async def main() -> None:
    async with async_session_maker() as db:
        result = await seed_demo_data(db)
        print(f"[seed_demo] {result}")


if __name__ == "__main__":
    asyncio.run(main())
