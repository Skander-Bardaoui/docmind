from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterator, Sequence
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Chunk, Document, DocumentStatus
from app.db.session import SessionLocal
from app.providers import get_embedding_provider
from app.services.ingestion.chunking import ChunkDraft, chunk_pages
from app.services.ingestion.cleaning import clean_pages
from app.services.ingestion.extractors import EmptyDocumentError, extract

logger = logging.getLogger(__name__)


class DocumentNotFoundError(LookupError):
    """Raised when the document id does not exist."""


def document_file_path(document_id: UUID, filename: str) -> Path:
    """Storage convention: UPLOAD_DIR/<document_id>/<filename>."""
    return settings.upload_dir / str(document_id) / Path(filename).name


async def index_document(document_id: UUID) -> None:
    """Run extraction, cleaning, chunking and embedding, then persist atomically."""
    async with SessionLocal() as session:
        document = await session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError(f"Document {document_id} not found")

        started = time.perf_counter()
        try:
            drafts = await _prepare_chunks(document, document_id)
            if not drafts:
                raise EmptyDocumentError(
                    f"{document.filename} produced no chunks after cleaning."
                )

            await session.execute(delete(Chunk).where(Chunk.document_id == document_id))
            await _embed_and_insert(session, document_id, drafts)

            document.status = DocumentStatus.INDEXED
            document.error_message = None
            await session.commit()

            logger.info(
                "document_id=%s phase=total duration_ms=%.1f chunks=%d status=indexed",
                document_id,
                (time.perf_counter() - started) * 1000,
                len(drafts),
            )
        except Exception as exc:
            await session.rollback()
            logger.exception("Indexation failed for document %s", document_id)
            await _mark_failed(document_id, exc)
            raise


async def _prepare_chunks(document: Document, document_id: UUID) -> list[ChunkDraft]:
    path = document_file_path(document_id, document.filename)

    started = time.perf_counter()
    pages = await asyncio.to_thread(extract, path)
    logger.info(
        "document_id=%s phase=extract duration_ms=%.1f pages=%d",
        document_id,
        (time.perf_counter() - started) * 1000,
        len(pages),
    )

    started = time.perf_counter()
    cleaned = clean_pages(pages)
    logger.info(
        "document_id=%s phase=clean duration_ms=%.1f pages=%d",
        document_id,
        (time.perf_counter() - started) * 1000,
        len(cleaned),
    )

    started = time.perf_counter()
    drafts = chunk_pages(cleaned, filename=document.filename)
    logger.info(
        "document_id=%s phase=chunk duration_ms=%.1f chunks=%d",
        document_id,
        (time.perf_counter() - started) * 1000,
        len(drafts),
    )
    return drafts


async def _embed_and_insert(
    session: AsyncSession, document_id: UUID, drafts: Sequence[ChunkDraft]
) -> None:
    provider = get_embedding_provider()
    batch_size = settings.embedding_batch_size
    started = time.perf_counter()
    inserted = 0

    for batch in _batched(drafts, batch_size):
        vectors = await provider.embed_documents([draft.content for draft in batch])
        session.add_all(
            [
                Chunk(
                    document_id=document_id,
                    content=draft.content,
                    page_number=draft.page_number,
                    chunk_index=draft.chunk_index,
                    embedding=vector,
                    chunk_metadata={"filename": draft.filename},
                )
                for draft, vector in zip(batch, vectors, strict=True)
            ]
        )
        await session.flush()
        inserted += len(batch)

    logger.info(
        "document_id=%s phase=embed duration_ms=%.1f chunks=%d",
        document_id,
        (time.perf_counter() - started) * 1000,
        inserted,
    )


def _batched(items: Sequence[ChunkDraft], size: int) -> Iterator[list[ChunkDraft]]:
    for start in range(0, len(items), size):
        yield list(items[start : start + size])


async def _mark_failed(document_id: UUID, exc: Exception) -> None:
    try:
        async with SessionLocal() as session:
            document = await session.get(Document, document_id)
            if document is None:
                return
            document.status = DocumentStatus.FAILED
            document.error_message = str(exc)[:1000]
            await session.commit()
    except Exception:
        logger.exception("Could not mark document %s as failed", document_id)
