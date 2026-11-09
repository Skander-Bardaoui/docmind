from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.models import User
from app.db.session import get_session
from app.schemas.search import SearchResultRead
from app.services.retrieval import search

logger = logging.getLogger(__name__)

router = APIRouter(tags=["search"])


@router.get("/search", response_model=list[SearchResultRead])
async def search_passages(
    q: str = Query(min_length=1, max_length=2000),
    k: int = Query(default=6, ge=1, le=50),
    document_ids: list[UUID] | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[SearchResultRead]:
    """Debug semantic search over the current user's indexed chunks."""
    query = q.strip()
    if not query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query must not be empty.",
        )

    results = await search(
        query, user.id, k=k, document_ids=document_ids, session=session
    )
    logger.info(
        "search user_id=%s k=%d document_filter=%s results=%d",
        user.id,
        k,
        bool(document_ids),
        len(results),
    )
    return [
        SearchResultRead(
            chunk_id=result.chunk.id,
            document_id=result.chunk.document_id,
            filename=result.filename,
            page_number=result.page,
            content=result.chunk.content,
            score=result.score,
        )
        for result in results
    ]
