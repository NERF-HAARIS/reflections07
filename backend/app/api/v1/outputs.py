import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import enforce_llm_rate_limit
from app.core.security import get_current_user
from app.db.session import get_db
from app.graphs.output_graph import (
    generate_monograph_pipeline,
    generate_year_plan_pipeline,
)
from app.models.output import Story, YearPlan
from app.models.user import User
from app.models.workspace import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/outputs", tags=["outputs"])


class YearPlanResponse(BaseModel):
    id: str
    commitments: dict
    guardrails: list[dict]
    first_decisive_move: dict
    is_stale: bool


class StoryResponse(BaseModel):
    id: str
    slug: str
    audience: str
    title: str
    markdown_body: str
    is_published: bool
    privacy_audit: dict
    is_stale: bool


class MoveCommitRequest(BaseModel):
    committed: bool


class StoryGenerateRequest(BaseModel):
    audience: Literal["PUBLIC", "CLOSE_CIRCLE", "TEAM"] = "PUBLIC"


class StoryPublishRequest(BaseModel):
    is_published: bool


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


def _serialize_plan(plan: YearPlan) -> YearPlanResponse:
    return YearPlanResponse(
        id=str(plan.id),
        commitments=plan.commitments or {},
        guardrails=plan.guardrails or [],
        first_decisive_move=plan.first_decisive_move or {},
        is_stale=plan.is_stale,
    )


def _serialize_story(story: Story) -> StoryResponse:
    return StoryResponse(
        id=str(story.id),
        slug=story.slug,
        audience=story.audience,
        title=story.title,
        markdown_body=story.markdown_body,
        is_published=story.is_published,
        privacy_audit=story.privacy_audit or {},
        is_stale=story.is_stale,
    )


@router.get("/plan", response_model=YearPlanResponse | None)
async def get_year_plan(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> YearPlanResponse | None:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    result = await db.execute(select(YearPlan).where(YearPlan.workspace_id == workspace_id))
    plan = result.scalar_one_or_none()
    return _serialize_plan(plan) if plan else None


@router.post(
    "/plan/generate",
    response_model=YearPlanResponse,
    dependencies=[Depends(enforce_llm_rate_limit)],
    summary="Convert findings into a realistic Year-Ahead Plan (Keep/Stop/Change + guardrails linked to finding_id)",
)
async def generate_year_plan(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> YearPlanResponse:
    ws = await _get_owned_workspace(db, workspace_id, current_user.id)
    try:
        plan = await generate_year_plan_pipeline(db, ws)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return _serialize_plan(plan)


@router.patch("/plan/move", response_model=YearPlanResponse)
async def toggle_first_decisive_move(
    workspace_id: uuid.UUID,
    payload: MoveCommitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> YearPlanResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    result = await db.execute(select(YearPlan).where(YearPlan.workspace_id == workspace_id))
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Year plan not generated yet.")

    move = dict(plan.first_decisive_move or {})
    move["committed"] = payload.committed
    plan.first_decisive_move = move
    await db.commit()
    await db.refresh(plan)
    return _serialize_plan(plan)


@router.get("/story", response_model=StoryResponse | None)
async def get_story(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoryResponse | None:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    result = await db.execute(select(Story).where(Story.workspace_id == workspace_id))
    story = result.scalar_one_or_none()
    return _serialize_story(story) if story else None


@router.post(
    "/story/generate",
    response_model=StoryResponse,
    dependencies=[Depends(enforce_llm_rate_limit)],
    summary="Generate a Shareable Year-in-Review Story (Monograph) via 2-Layer Privacy Firewall",
)
async def generate_story(
    workspace_id: uuid.UUID,
    payload: StoryGenerateRequest = StoryGenerateRequest(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoryResponse:
    ws = await _get_owned_workspace(db, workspace_id, current_user.id)
    try:
        story = await generate_monograph_pipeline(db, ws, audience=payload.audience)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _serialize_story(story)


@router.patch("/story/publish", response_model=StoryResponse)
async def publish_story(
    workspace_id: uuid.UUID,
    payload: StoryPublishRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoryResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    result = await db.execute(select(Story).where(Story.workspace_id == workspace_id))
    story = result.scalar_one_or_none()
    if story is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Monograph not generated yet.")

    story.is_published = payload.is_published
    await db.commit()
    await db.refresh(story)
    return _serialize_story(story)
