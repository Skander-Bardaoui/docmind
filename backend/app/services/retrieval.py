from __future__ import annotations

import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Chunk, Document
from app.db.session import SessionLocal
from app.providers import get_embedding_provider
from app.services.reranking import get_reranker

logger = logging.getLogger(__name__)

_FRENCH_CONFIG = literal_column("'french'::regconfig")
_ENGLISH_CONFIG = literal_column("'english'::regconfig")


class RetrievedChunk(NamedTuple):
    """A matching chunk with its relevance score and citation metadata."""

    chunk: Chunk
    score: float
    filename: str
    page: int | None


@dataclass
class _Candidate:
    chunk: Chunk
    filename: str
    page: int | None
    vector_score: float | None = None
    text_score: float | None = None
    fused_score: float = 0.0


async def search(
    query: str,
    user_id: UUID,
    k: int = 6,
    document_ids: Sequence[UUID] | None = None,
    *,
    session: AsyncSession | None = None,
    threshold: float | None = None,
    hybrid: bool | None = None,
    rerank: bool | None = None,
) -> list[RetrievedChunk]:
    """Search the user's chunks with optional hybrid retrieval and reranking."""
    if k < 1:
        raise ValueError("k must be greater than or equal to 1.")

    vector = await get_embedding_provider().embed_query(query)
    return await search_by_vector(
        query,
        vector,
        user_id,
        k,
        document_ids,
        session=session,
        threshold=threshold,
        hybrid=hybrid,
        rerank=rerank,
    )


async def search_by_vector(
    query: str,
    vector: list[float],
    user_id: UUID,
    k: int = 6,
    document_ids: Sequence[UUID] | None = None,
    *,
    session: AsyncSession | None = None,
    threshold: float | None = None,
    hybrid: bool | None = None,
    rerank: bool | None = None,
) -> list[RetrievedChunk]:
    """Search with an already computed query vector (used by the evaluator)."""
    if k < 1:
        raise ValueError("k must be greater than or equal to 1.")

    use_hybrid = settings.hybrid_search_enabled if hybrid is None else hybrid
    use_rerank = settings.rerank_enabled if rerank is None else rerank
    threshold_value = (
        settings.similarity_threshold if threshold is None else threshold
    )

    candidate_limit = max(k, settings.rerank_candidates) if use_rerank else k
    if use_hybrid:
        candidate_limit = max(candidate_limit, settings.hybrid_candidate_limit)

    if session is None:
        async with SessionLocal() as own_session:
            return await _run_search(
                own_session,
                query,
                vector,
                user_id,
                k,
                document_ids,
                threshold_value,
                use_hybrid,
                use_rerank,
                candidate_limit,
            )
    return await _run_search(
        session,
        query,
        vector,
        user_id,
        k,
        document_ids,
        threshold_value,
        use_hybrid,
        use_rerank,
        candidate_limit,
    )


async def _run_search(
    session: AsyncSession,
    query: str,
    vector: list[float],
    user_id: UUID,
    k: int,
    document_ids: Sequence[UUID] | None,
    threshold: float,
    use_hybrid: bool,
    use_rerank: bool,
    candidate_limit: int,
) -> list[RetrievedChunk]:
    vector_candidates = await _vector_candidates(
        session, vector, user_id, document_ids, threshold, candidate_limit
    )
    text_candidates: list[_Candidate] = []
    if use_hybrid:
        text_candidates = await _text_candidates(
            session, query, user_id, document_ids, candidate_limit
        )

    if use_hybrid:
        candidates = _reciprocal_rank_fusion(
            vector_candidates, text_candidates, settings.rrf_k
        )
    else:
        candidates = vector_candidates

    if not candidates:
        logger.debug(
            "retrieval user_id=%s hybrid=%s rerank=%s results=0",
            user_id,
            use_hybrid,
            use_rerank,
        )
        return []

    if use_rerank:
        pool = candidates[: max(k, settings.rerank_candidates)]
        try:
            results = await _rerank(query, pool, k)
        except Exception:
            logger.exception("Reranking failed; falling back to fusion order")
            results = _finalize(pool[:k], use_hybrid)
    else:
        results = _finalize(candidates[:k], use_hybrid)

    logger.debug(
        "retrieval user_id=%s hybrid=%s rerank=%s candidates=%d results=%d",
        user_id,
        use_hybrid,
        use_rerank,
        len(candidates),
        len(results),
    )
    return results


async def _vector_candidates(
    session: AsyncSession,
    vector: list[float],
    user_id: UUID,
    document_ids: Sequence[UUID] | None,
    threshold: float,
    limit: int,
) -> list[_Candidate]:
    distance = Chunk.embedding.cosine_distance(vector)
    max_distance = 1.0 - threshold
    stmt = (
        select(Chunk, Document.filename, distance.label("distance"))
        .join(Document, Chunk.document_id == Document.id)
        .where(Document.user_id == user_id)
        .where(distance <= max_distance)
        .order_by(distance.asc(), Chunk.id.asc())
        .limit(limit)
    )
    if document_ids is not None:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))

    rows = (await session.execute(stmt)).all()
    return [
        _Candidate(
            chunk=chunk,
            filename=filename,
            page=chunk.page_number,
            vector_score=1.0 - float(distance_value),
        )
        for chunk, filename, distance_value in rows
    ]


async def _text_candidates(
    session: AsyncSession,
    query: str,
    user_id: UUID,
    document_ids: Sequence[UUID] | None,
    limit: int,
) -> list[_Candidate]:
    french_query = func.websearch_to_tsquery(_FRENCH_CONFIG, query)
    english_query = func.websearch_to_tsquery(_ENGLISH_CONFIG, query)
    rank = func.ts_rank_cd(Chunk.content_tsv_fr, french_query) + func.ts_rank_cd(
        Chunk.content_tsv_en, english_query
    )
    stmt = (
        select(Chunk, Document.filename, rank.label("text_rank"))
        .join(Document, Chunk.document_id == Document.id)
        .where(Document.user_id == user_id)
        .where(
            or_(
                Chunk.content_tsv_fr.op("@@")(french_query),
                Chunk.content_tsv_en.op("@@")(english_query),
            )
        )
        .order_by(rank.desc(), Chunk.id.asc())
        .limit(limit)
    )
    if document_ids is not None:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))

    rows = (await session.execute(stmt)).all()
    return [
        _Candidate(
            chunk=chunk,
            filename=filename,
            page=chunk.page_number,
            text_score=float(rank_value),
        )
        for chunk, filename, rank_value in rows
    ]


def _reciprocal_rank_fusion(
    vector_candidates: Sequence[_Candidate],
    text_candidates: Sequence[_Candidate],
    rrf_k: int,
) -> list[_Candidate]:
    by_id: dict[UUID, _Candidate] = {}
    scores: dict[UUID, float] = {}

    for rank, candidate in enumerate(vector_candidates, start=1):
        by_id.setdefault(candidate.chunk.id, candidate)
        scores[candidate.chunk.id] = scores.get(candidate.chunk.id, 0.0) + (
            1.0 / (rrf_k + rank)
        )
    for rank, candidate in enumerate(text_candidates, start=1):
        by_id.setdefault(candidate.chunk.id, candidate)
        scores[candidate.chunk.id] = scores.get(candidate.chunk.id, 0.0) + (
            1.0 / (rrf_k + rank)
        )

    for chunk_id, candidate in by_id.items():
        candidate.fused_score = scores[chunk_id]
    return sorted(
        by_id.values(), key=lambda candidate: (-candidate.fused_score, str(candidate.chunk.id))
    )


def _finalize(candidates: Sequence[_Candidate], use_hybrid: bool) -> list[RetrievedChunk]:
    best_fused = max((candidate.fused_score for candidate in candidates), default=0.0)
    results: list[RetrievedChunk] = []
    for candidate in candidates:
        if use_hybrid:
            score = candidate.fused_score / best_fused if best_fused > 0 else 0.0
        else:
            score = candidate.vector_score or 0.0
        results.append(
            RetrievedChunk(
                chunk=candidate.chunk,
                score=score,
                filename=candidate.filename,
                page=candidate.page,
            )
        )
    return results


async def _rerank(
    query: str, candidates: Sequence[_Candidate], k: int
) -> list[RetrievedChunk]:
    reranker = get_reranker(settings.rerank_model, settings.rerank_batch_size)
    scores = await reranker.score(
        query, [candidate.chunk.content for candidate in candidates]
    )
    if len(scores) != len(candidates):
        raise ValueError("Reranker returned an unexpected number of scores.")

    scored = [
        (candidate, _sigmoid(score))
        for candidate, score in zip(candidates, scores, strict=True)
    ]
    scored.sort(key=lambda item: (-item[1], str(item[0].chunk.id)))
    return [
        RetrievedChunk(
            chunk=candidate.chunk,
            score=score,
            filename=candidate.filename,
            page=candidate.page,
        )
        for candidate, score in scored[:k]
    ]


def _sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exponential = math.exp(value)
    return exponential / (1.0 + exponential)
