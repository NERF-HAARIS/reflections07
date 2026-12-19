import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import enforce_llm_rate_limit
from app.core.security import get_current_user
from app.db.session import get_db
from app.graphs.challenge_graph import run_hybrid_qa
from app.models.reckoning import QAMessage
from app.models.user import User
from app.models.workspace import Workspace

router = APIRouter(prefix="/workspaces/{workspace_id}/qa", tags=["qa"])


class QAMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    citations: list[str]
    evidence_strength: str | None
    epistemic_caveat: str | None
    created_at: datetime


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1500)


class AskResponse(BaseModel):
    user_message: QAMessageResponse
    assistant_message: QAMessageResponse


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


def _serialize_qa(m: QAMessage) -> QAMessageResponse:
    return QAMessageResponse(
        id=str(m.id),
        role=m.role,
        content=m.content,
        citations=m.citations or [],
        evidence_strength=m.evidence_strength,
        epistemic_caveat=m.epistemic_caveat,
        created_at=m.created_at,
    )


@router.get("", response_model=list[QAMessageResponse])
async def list_qa_messages(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[QAMessageResponse]:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    rows = await db.execute(
        select(QAMessage)
        .where(QAMessage.workspace_id == workspace_id)
        .order_by(QAMessage.created_at.asc())
    )
    return [_serialize_qa(m) for m in rows.scalars().all()]


@router.post(
    "/ask",
    response_model=AskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_llm_rate_limit)],
    summary="Ask anything about the year using hybrid SQL telemetry and pgvector semantic search",
)
async def ask_record(
    workspace_id: uuid.UUID,
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AskResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    user_msg, assistant_msg = await run_hybrid_qa(
        db=db,
        workspace_id=workspace_id,
        question=payload.question,
    )
    return AskResponse(
        user_message=_serialize_qa(user_msg),
        assistant_message=_serialize_qa(assistant_msg),
    )
