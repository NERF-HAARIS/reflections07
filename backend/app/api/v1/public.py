from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.output import Story

router = APIRouter(prefix="/public", tags=["public"])


class PublicStoryResponse(BaseModel):
    slug: str
    audience: str
    title: str
    markdown_body: str
    privacy_audit: dict


@router.get(
    "/stories/{slug}",
    response_model=PublicStoryResponse,
    summary="Fetch a published public Year-in-Review Story strictly omitting private entries",
)
async def get_public_story(slug: str, db: AsyncSession = Depends(get_db)) -> PublicStoryResponse:
    result = await db.execute(
        select(Story).where(Story.slug == slug, Story.is_published.is_(True))
    )
    story = result.scalar_one_or_none()
    if story is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Published monograph not found.")

    return PublicStoryResponse(
        slug=story.slug,
        audience=story.audience,
        title=story.title,
        markdown_body=story.markdown_body,
        privacy_audit=story.privacy_audit or {},
    )
