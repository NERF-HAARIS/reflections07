import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.workspace import Workspace

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


class WorkspaceResponse(BaseModel):
    id: str
    title: str
    mode: str
    year: int
    redacted_terms: list[str]
    status: str


class WorkspaceCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    mode: str = Field(default="PERSONAL", pattern="^(PERSONAL|TEAM)$")
    year: int = Field(default=2026, ge=2000, le=2100)


class RedactedTermsUpdateRequest(BaseModel):
    redacted_terms: list[str] = Field(default_factory=list, max_length=100)


@router.get("", response_model=list[WorkspaceResponse], summary="List Personal and Team reflection workspaces")
async def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[WorkspaceResponse]:
    result = await db.execute(
        select(Workspace).where(Workspace.user_id == current_user.id).order_by(Workspace.created_at.asc())
    )
    rows = result.scalars().all()
    return [
        WorkspaceResponse(
            id=str(ws.id),
            title=ws.title,
            mode=ws.mode,
            year=ws.year,
            redacted_terms=ws.redacted_terms or [],
            status=ws.status,
        )
        for ws in rows
    ]


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    ws = Workspace(
        user_id=current_user.id,
        title=payload.title.strip(),
        mode=payload.mode,
        year=payload.year,
        redacted_terms=[],
        status="EMPTY",
    )
    db.add(ws)
    await db.commit()
    await db.refresh(ws)
    return WorkspaceResponse(
        id=str(ws.id),
        title=ws.title,
        mode=ws.mode,
        year=ws.year,
        redacted_terms=ws.redacted_terms or [],
        status=ws.status,
    )


@router.patch("/{workspace_id}/redacted-terms", response_model=WorkspaceResponse)
async def update_redacted_terms(
    workspace_id: uuid.UUID,
    payload: RedactedTermsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    result = await db.execute(
        select(Workspace).where(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
    )
    ws = result.scalar_one_or_none()
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    cleaned = [term.strip()[:120] for term in payload.redacted_terms if term.strip()]
    ws.redacted_terms = list(dict.fromkeys(cleaned))[:100]
    await db.commit()
    await db.refresh(ws)
    return WorkspaceResponse(
        id=str(ws.id),
        title=ws.title,
        mode=ws.mode,
        year=ws.year,
        redacted_terms=ws.redacted_terms or [],
        status=ws.status,
    )
