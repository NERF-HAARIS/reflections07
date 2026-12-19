import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rate_limit import enforce_llm_rate_limit
from app.core.security import get_current_user
from app.db.session import get_db
from app.graphs.challenge_graph import run_dialectical_challenge
from app.graphs.reckoning_graph import run_reckoning_pipeline
from app.models.reckoning import Finding, FindingRevision
from app.models.user import User
from app.models.workspace import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/findings", tags=["findings"])


class RevisionResponse(BaseModel):
    id: str
    version: int
    user_challenge: str
    assistant_response: str
    previous_thesis: str
    new_thesis: str
    outcome: str
    created_at: datetime


class FindingResponse(BaseModel):
    id: str
    kind: str
    title: str
    thesis: str
    evidence_strength: str
    epistemic_caveat: str
    cited_atom_ids: list[str]
    status: str
    version: int
    contains_private_evidence: bool
    revisions: list[RevisionResponse] = Field(default_factory=list)


class StatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(PROPOSED|ACCEPTED|DISMISSED)$")


class ChallengeRequest(BaseModel):
    user_challenge: str = Field(min_length=3, max_length=2000)


class ChallengeResponse(BaseModel):
    finding: FindingResponse
    revision: RevisionResponse


async def _get_owned_workspace(
    db: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> Workspace:
    res = await db.execute(
        select(Workspace).where(Workspace.id == workspace_id, Workspace.user_id == user_id)
    )
    ws = res.scalar_one_or_none()
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    return ws


def _serialize_revision(r: FindingRevision) -> RevisionResponse:
    return RevisionResponse(
        id=str(r.id),
        version=r.version,
        user_challenge=r.user_challenge,
        assistant_response=r.assistant_response,
        previous_thesis=r.previous_thesis,
        new_thesis=r.new_thesis,
        outcome=r.outcome,
        created_at=r.created_at,
    )


def _serialize_finding(f: Finding, revisions: list[FindingRevision] | None = None) -> FindingResponse:
    revs = revisions if revisions is not None else list(f.revisions or [])
    revs_sorted = sorted(revs, key=lambda r: r.created_at)
    return FindingResponse(
        id=str(f.id),
        kind=f.kind,
        title=f.title,
        thesis=f.thesis,
        evidence_strength=f.evidence_strength,
        epistemic_caveat=f.epistemic_caveat,
        cited_atom_ids=f.cited_atom_ids or [],
        status=f.status,
        version=f.version,
        contains_private_evidence=f.contains_private_evidence,
        revisions=[_serialize_revision(r) for r in revs_sorted],
    )


@router.get(
    "",
    response_model=list[FindingResponse],
    summary="List uncovered patterns, turning points, and blind spots (with revisions)",
)
async def list_findings(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[FindingResponse]:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    rows = await db.execute(
        select(Finding)
        .options(selectinload(Finding.revisions))
        .where(Finding.workspace_id == workspace_id)
        .order_by(Finding.updated_at.desc())
    )
    return [_serialize_finding(f) for f in rows.scalars().all()]


@router.post(
    "/run",
    response_model=list[FindingResponse],
    dependencies=[Depends(enforce_llm_rate_limit)],
    summary="Uncover patterns, turning points, and blind spots (including silence gaps) with cited evidence",
)
async def run_reckoning(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[FindingResponse]:
    ws = await _get_owned_workspace(db, workspace_id, current_user.id)
    try:
        created = await run_reckoning_pipeline(
            db=db,
            workspace_id=ws.id,
            workspace_title=ws.title,
            workspace_mode=ws.mode,
            year=ws.year,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return [_serialize_finding(f, revisions=[]) for f in created]


@router.patch("/{finding_id}/status", response_model=FindingResponse)
async def update_finding_status(
    workspace_id: uuid.UUID,
    finding_id: uuid.UUID,
    payload: StatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FindingResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    res = await db.execute(
        select(Finding)
        .options(selectinload(Finding.revisions))
        .where(Finding.id == finding_id, Finding.workspace_id == workspace_id)
    )
    finding = res.scalar_one_or_none()
    if finding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")

    finding.status = payload.status
    await db.commit()
    await db.refresh(finding)
    return _serialize_finding(finding)


@router.post(
    "/{finding_id}/challenge",
    response_model=ChallengeResponse,
    dependencies=[Depends(enforce_llm_rate_limit)],
    summary="Challenge and reshape a finding thesis against cited evidence",
)
async def challenge_finding(
    workspace_id: uuid.UUID,
    finding_id: uuid.UUID,
    payload: ChallengeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChallengeResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    res = await db.execute(
        select(Finding)
        .options(selectinload(Finding.revisions))
        .where(Finding.id == finding_id, Finding.workspace_id == workspace_id)
    )
    finding = res.scalar_one_or_none()
    if finding is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")

    updated_finding, revision = await run_dialectical_challenge(
        db=db,
        finding=finding,
        user_challenge=payload.user_challenge,
    )
    revs_res = await db.execute(
        select(FindingRevision)
        .where(FindingRevision.finding_id == updated_finding.id)
        .order_by(FindingRevision.created_at.asc())
    )
    revs = list(revs_res.scalars().all())
    return ChallengeResponse(
        finding=_serialize_finding(updated_finding, revisions=revs),
        revision=_serialize_revision(revision),
    )
