import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.evidence import EvidenceAtom, MonthlyTelemetry, Source
from app.models.output import Story, YearPlan
from app.models.reckoning import Finding
from app.models.user import User
from app.models.workspace import Workspace
from app.services.ingestion import (
    SUPPORTED_EXTENSIONS,
    ingest_pasted_note,
    ingest_uploaded_file,
    sanitize_filename,
)
from app.services.telemetry import recompute_monthly_telemetry

router = APIRouter(prefix="/workspaces/{workspace_id}/sources", tags=["sources"])


class SourceResponse(BaseModel):
    id: str
    filename: str
    source_type: str
    is_private: bool
    atom_count: int
    created_at: datetime


class TelemetryMonthResponse(BaseModel):
    month_key: str
    total_atoms: int
    narrative_count: int
    meeting_hours: float
    after_hours_events: int
    total_spend: float
    silence_gap_days: int
    is_thin_evidence: bool


class NoteCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    content: str = Field(min_length=1, max_length=50000)
    occurred_date: str | None = Field(default=None, max_length=32)
    source_type: str = Field(default="JOURNAL", pattern="^(JOURNAL|RETRO|LOG)$")
    is_private: bool = False


class PrivacyToggleRequest(BaseModel):
    is_private: bool


class EvidenceDetailResponse(BaseModel):
    id: str
    ref_code: str
    source_id: str
    source_filename: str
    source_type: str
    modality: str
    occurred_at: datetime | None
    month_key: str
    content: str
    numeric_value: float | None
    category: str | None
    is_private: bool


async def _get_owned_workspace(
    db: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> Workspace:
    result = await db.execute(
        select(Workspace).where(Workspace.id == workspace_id, Workspace.user_id == user_id)
    )
    ws = result.scalar_one_or_none()
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    return ws


def _serialize_source(s: Source) -> SourceResponse:
    return SourceResponse(
        id=str(s.id),
        filename=s.filename,
        source_type=s.source_type,
        is_private=s.is_private,
        atom_count=s.atom_count,
        created_at=s.created_at,
    )


@router.get("", response_model=list[SourceResponse])
async def list_sources(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SourceResponse]:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    rows = await db.execute(
        select(Source).where(Source.workspace_id == workspace_id).order_by(Source.created_at.desc())
    )
    return [_serialize_source(s) for s in rows.scalars().all()]


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    """Read an uploaded file in chunks and reject payloads exceeding max_bytes before OOM."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File '{sanitize_filename(upload.filename or 'upload')}' exceeds the {max_bytes // (1024 * 1024)} MB upload limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/upload",
    response_model=list[SourceResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Ingest multi-format year artifacts (calendars, CSVs, journals, logs, retrospectives)",
)
async def upload_sources(
    workspace_id: uuid.UUID,
    files: list[UploadFile] = File(...),
    is_private: bool = Form(False),
    source_type: str | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SourceResponse]:
    """Parse .ics calendars, .csv expense/activity logs, .md/.txt journals, and .pdf/.docx retrospectives strictly in memory."""
    ws = await _get_owned_workspace(db, workspace_id, current_user.id)
    settings = get_settings()
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided.")
    if len(files) > settings.MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Upload at most {settings.MAX_UPLOAD_FILES} files per request.",
        )

    created: list[Source] = []
    for f in files:
        safe_name = sanitize_filename(f.filename or "upload.txt")
        ext = Path(safe_name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
            )
        raw_bytes = await _read_upload_bounded(f, settings.MAX_UPLOAD_BYTES)
        try:
            src = await ingest_uploaded_file(
                db=db,
                workspace=ws,
                filename=safe_name,
                raw_bytes=raw_bytes,
                is_private=is_private,
                explicit_source_type=source_type,
            )
            created.append(src)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return [_serialize_source(s) for s in created]


@router.post(
    "/note",
    response_model=SourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest quick-pasted journal note, project log, or retrospective",
)
async def create_note_source(
    workspace_id: uuid.UUID,
    payload: NoteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceResponse:
    ws = await _get_owned_workspace(db, workspace_id, current_user.id)
    try:
        src = await ingest_pasted_note(
            db=db,
            workspace=ws,
            title=payload.title,
            content=payload.content,
            occurred_date=payload.occurred_date,
            source_type=payload.source_type,
            is_private=payload.is_private,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _serialize_source(src)


@router.patch("/{source_id}/privacy", response_model=SourceResponse)
async def toggle_source_privacy(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    payload: PrivacyToggleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SourceResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.workspace_id == workspace_id)
    )
    src = result.scalar_one_or_none()
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found.")

    src.is_private = payload.is_private
    await db.execute(
        update(EvidenceAtom)
        .where(EvidenceAtom.source_id == source_id)
        .values(is_private=payload.is_private)
    )

    # Recompute contains_private_evidence on findings using current private ref_codes
    priv_rows = await db.execute(
        select(EvidenceAtom.ref_code).where(
            EvidenceAtom.workspace_id == workspace_id,
            EvidenceAtom.is_private.is_(True),
        )
    )
    private_refs = set(priv_rows.scalars().all())
    findings_res = await db.execute(select(Finding).where(Finding.workspace_id == workspace_id))
    for finding in findings_res.scalars().all():
        cited = set(finding.cited_atom_ids or [])
        finding.contains_private_evidence = bool(cited & private_refs)

    # Mark downstream plan/story stale whenever privacy boundaries shift
    await db.execute(
        update(YearPlan).where(YearPlan.workspace_id == workspace_id).values(is_stale=True)
    )
    await db.execute(
        update(Story).where(Story.workspace_id == workspace_id).values(is_stale=True)
    )

    await db.commit()
    await db.refresh(src)
    return _serialize_source(src)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    ws = await _get_owned_workspace(db, workspace_id, current_user.id)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.workspace_id == workspace_id)
    )
    src = result.scalar_one_or_none()
    if src is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found.")

    await db.delete(src)
    await db.flush()
    await recompute_monthly_telemetry(db, workspace_id, year=ws.year)
    await db.commit()


@router.get("/telemetry", response_model=list[TelemetryMonthResponse])
async def list_monthly_telemetry(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[TelemetryMonthResponse]:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    rows = await db.execute(
        select(MonthlyTelemetry)
        .where(MonthlyTelemetry.workspace_id == workspace_id)
        .order_by(MonthlyTelemetry.month_key.asc())
    )
    return [
        TelemetryMonthResponse(
            month_key=m.month_key,
            total_atoms=m.total_atoms,
            narrative_count=m.narrative_count,
            meeting_hours=m.meeting_hours,
            after_hours_events=m.after_hours_events,
            total_spend=m.total_spend,
            silence_gap_days=m.silence_gap_days,
            is_thin_evidence=m.is_thin_evidence,
        )
        for m in rows.scalars().all()
    ]


@router.get("/evidence/{ref_code}", response_model=EvidenceDetailResponse)
async def get_evidence_by_ref_code(
    workspace_id: uuid.UUID,
    ref_code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EvidenceDetailResponse:
    await _get_owned_workspace(db, workspace_id, current_user.id)
    normalized_code = ref_code.strip().upper()
    row = await db.execute(
        select(EvidenceAtom, Source)
        .join(Source, EvidenceAtom.source_id == Source.id)
        .where(
            EvidenceAtom.workspace_id == workspace_id,
            EvidenceAtom.ref_code == normalized_code,
        )
    )
    match = row.first()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Evidence atom '{normalized_code}' not found.")

    atom, src = match
    return EvidenceDetailResponse(
        id=str(atom.id),
        ref_code=atom.ref_code,
        source_id=str(src.id),
        source_filename=src.filename,
        source_type=src.source_type,
        modality=atom.modality,
        occurred_at=atom.occurred_at,
        month_key=atom.month_key,
        content=atom.content,
        numeric_value=atom.numeric_value,
        category=atom.category,
        is_private=atom.is_private,
    )
