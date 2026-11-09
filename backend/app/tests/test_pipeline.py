import shutil
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.models import Chunk, Document, DocumentStatus, User
from app.services.ingestion import pipeline
from app.services.ingestion.extractors import EmptyDocumentError

FIXTURES = Path(__file__).parent / "fixtures"

pytestmark = pytest.mark.integration


@pytest.fixture
async def session_factory(monkeypatch):
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(pipeline, "SessionLocal", factory)
    yield factory
    await engine.dispose()


async def _create_document(
    session_factory: async_sessionmaker, filename: str, source: Path
) -> Document:
    async with session_factory() as session:
        user = User(
            email=f"pipeline-{uuid4().hex}@example.com", password_hash="not-used"
        )
        session.add(user)
        await session.flush()
        document = Document(
            user_id=user.id,
            filename=filename,
            mime_type="application/octet-stream",
            size=source.stat().st_size,
            status=DocumentStatus.PENDING,
        )
        session.add(document)
        await session.commit()

    destination = pipeline.document_file_path(document.id, filename)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return document


async def _cleanup(session_factory: async_sessionmaker, document: Document) -> None:
    async with session_factory() as session:
        await session.execute(delete(Chunk).where(Chunk.document_id == document.id))
        await session.execute(delete(Document).where(Document.id == document.id))
        await session.execute(delete(User).where(User.id == document.user_id))
        await session.commit()

    shutil.rmtree(
        pipeline.document_file_path(document.id, document.filename).parent,
        ignore_errors=True,
    )


async def _chunk_count(session_factory: async_sessionmaker, document_id) -> int:
    async with session_factory() as session:
        return await session.scalar(
            select(func.count(Chunk.id)).where(Chunk.document_id == document_id)
        )


async def test_index_document_indexes_chunks_and_updates_status(session_factory):
    document = await _create_document(
        session_factory, "sample.txt", FIXTURES / "sample.txt"
    )
    try:
        assert await _chunk_count(session_factory, document.id) == 0

        await pipeline.index_document(document.id)

        async with session_factory() as session:
            stored = await session.get(Document, document.id)
            assert stored.status == DocumentStatus.INDEXED
            assert stored.error_message is None

            chunks = (
                await session.execute(
                    select(Chunk)
                    .where(Chunk.document_id == document.id)
                    .order_by(Chunk.chunk_index)
                )
            ).scalars().all()

        assert len(chunks) >= 2
        assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
        assert {chunk.page_number for chunk in chunks} == {1}
        assert all(
            len(chunk.embedding) == settings.embedding_dim for chunk in chunks
        )
        assert all(
            chunk.chunk_metadata["filename"] == "sample.txt" for chunk in chunks
        )
    finally:
        await _cleanup(session_factory, document)


async def test_index_document_marks_failed_without_chunks(session_factory):
    document = await _create_document(
        session_factory, "scanned.pdf", FIXTURES / "scanned.pdf"
    )
    try:
        with pytest.raises(EmptyDocumentError):
            await pipeline.index_document(document.id)

        async with session_factory() as session:
            stored = await session.get(Document, document.id)
            assert stored.status == DocumentStatus.FAILED
            assert stored.error_message is not None
            assert "scanned" in stored.error_message

        assert await _chunk_count(session_factory, document.id) == 0
    finally:
        await _cleanup(session_factory, document)


class _FailingEmbeddings:
    def __init__(self) -> None:
        self.calls = 0

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        if self.calls >= 2:
            raise RuntimeError("embedding backend down")
        return [[0.0] * settings.embedding_dim for _ in texts]

    async def embed_query(self, text: str) -> list[float]:
        return [0.0] * settings.embedding_dim


async def test_failure_on_second_batch_rolls_back_every_chunk(
    session_factory, monkeypatch, tmp_path
):
    source = tmp_path / "long.txt"
    source.write_text(
        (FIXTURES / "sample.txt").read_text(encoding="utf-8") * 5,
        encoding="utf-8",
    )
    document = await _create_document(session_factory, "long.txt", source)
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    monkeypatch.setattr(pipeline, "get_embedding_provider", lambda: _FailingEmbeddings())

    try:
        with pytest.raises(RuntimeError, match="embedding backend down"):
            await pipeline.index_document(document.id)

        async with session_factory() as session:
            stored = await session.get(Document, document.id)
            assert stored.status == DocumentStatus.FAILED
            assert "embedding backend down" in stored.error_message

        assert await _chunk_count(session_factory, document.id) == 0
    finally:
        await _cleanup(session_factory, document)
