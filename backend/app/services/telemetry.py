import uuid
from collections import defaultdict
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evidence import EvidenceAtom, MonthlyTelemetry


async def recompute_monthly_telemetry(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    year: int = 2026,
) -> list[MonthlyTelemetry]:
    """Deterministically compute 12-month telemetry rollups and silence gaps."""
    await db.execute(
        delete(MonthlyTelemetry).where(MonthlyTelemetry.workspace_id == workspace_id)
    )

    result = await db.execute(
        select(EvidenceAtom).where(EvidenceAtom.workspace_id == workspace_id)
    )
    atoms = result.scalars().all()

    by_month: dict[str, list[EvidenceAtom]] = defaultdict(list)
    for atom in atoms:
        by_month[atom.month_key].append(atom)

    rows: list[MonthlyTelemetry] = []
    for month_num in range(1, 13):
        month_key = f"{year}-{month_num:02d}"
        month_atoms = by_month.get(month_key, [])

        total_atoms = len(month_atoms)
        narrative_atoms = [a for a in month_atoms if a.modality == "NARRATIVE"]
        calendar_atoms = [a for a in month_atoms if a.modality == "CALENDAR_EVENT"]
        quant_atoms = [a for a in month_atoms if a.modality == "QUANTITATIVE_ROW"]

        meeting_hours = round(
            sum(float(a.numeric_value or 0.0) for a in calendar_atoms), 1
        )
        after_hours_events = sum(
            1 for a in calendar_atoms if bool((a.meta or {}).get("after_hours", False))
        )
        total_spend = round(
            sum(
                float(a.numeric_value or 0.0)
                for a in quant_atoms
                if (a.category or "").lower() in {"expense", "spend", "travel", "software", "dining"}
                or (a.meta or {}).get("is_spend", False)
            ),
            2,
        )

        # Compute max gap in days between narrative entries (or full month ~28-30 if 0-1 entries)
        narrative_days = sorted(
            {
                a.occurred_at.day
                for a in narrative_atoms
                if isinstance(a.occurred_at, datetime)
            }
        )
        if not narrative_days:
            silence_gap_days = 30
        elif len(narrative_days) == 1:
            silence_gap_days = max(narrative_days[0] - 1, 30 - narrative_days[0])
        else:
            gaps = [narrative_days[0] - 1, 30 - narrative_days[-1]]
            for i in range(1, len(narrative_days)):
                gaps.append(narrative_days[i] - narrative_days[i - 1])
            silence_gap_days = max(gaps)

        is_thin_evidence = total_atoms < 3

        telemetry = MonthlyTelemetry(
            workspace_id=workspace_id,
            month_key=month_key,
            total_atoms=total_atoms,
            narrative_count=len(narrative_atoms),
            meeting_hours=meeting_hours,
            after_hours_events=after_hours_events,
            total_spend=total_spend,
            silence_gap_days=silence_gap_days,
            is_thin_evidence=is_thin_evidence,
            metrics_json={
                "calendar_count": len(calendar_atoms),
                "quant_count": len(quant_atoms),
            },
        )
        db.add(telemetry)
        rows.append(telemetry)

    await db.flush()
    return rows
