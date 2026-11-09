from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.models import Chunk, Document, User
from app.services import retrieval
from app.services.retrieval import search

pytestmark = pytest.mark.integration


def _unit_vector(index: int) -> list[float]:
    vector = [0.0] * settings.embedding_dim
    vector[index] = 1.0
    return vector


class FakeEmbeddings:
    def __init__(self, vector: list[float]) -> None:
        self.vector = vector
        self.queries: list[str] = []

    async def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return self.vector

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.vector for _ in texts]


@dataclass
class RetrievalData:
    session_factory: async_sessionmaker
    fake: FakeEmbeddings
    user_id: UUID
    other_user_id: UUID
    document_a_id: UUID
    document_b_id: UUID
    chunk_a_id: UUID
    chunk_b_id: UUID
    chunk_c_id: UUID


@pytest.fixture
async def retrieval_data(monkeypatch) -> AsyncIterator[RetrievalData]:
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    fake = FakeEmbeddings(_unit_vector(0))
    monkeypatch.setattr(retrieval, "get_embedding_provider", lambda: fake)

    async with factory() as session:
        user = User(
            email=f"retrieval-{uuid4().hex}@example.com", password_hash="not-used"
        )
        session.add(user)
        await session.flush()

        document_a = Document(
            user_id=user.id,
            filename="doc-a.txt",
            mime_type="text/plain",
            size=10,
        )
        document_b = Document(
            user_id=user.id,
            filename="doc-b.txt",
            mime_type="text/plain",
            size=10,
        )
        session.add_all([document_a, document_b])
        await session.flush()

        chunk_a = Chunk(
            document_id=document_a.id,
            content="alpha",
            page_number=3,
            chunk_index=0,
            embedding=_unit_vector(0),
        )
        chunk_b = Chunk(
            document_id=document_b.id,
            content="beta",
            page_number=1,
            chunk_index=0,
            embedding=_unit_vector(1),
        )
        chunk_c = Chunk(
            document_id=document_a.id,
            content="gamma",
            page_number=7,
            chunk_index=1,
            embedding=_unit_vector(2),
        )
        session.add_all([chunk_a, chunk_b, chunk_c])
        await session.commit()

        data = RetrievalData(
            session_factory=factory,
            fake=fake,
            user_id=user.id,
            other_user_id=uuid4(),
            document_a_id=document_a.id,
            document_b_id=document_b.id,
            chunk_a_id=chunk_a.id,
            chunk_b_id=chunk_b.id,
            chunk_c_id=chunk_c.id,
        )

    try:
        yield data
    finally:
        async with factory() as session:
            await session.execute(
                delete(Chunk).where(
                    Chunk.document_id.in_([data.document_a_id, data.document_b_id])
                )
            )
            await session.execute(
                delete(Document).where(
                    Document.id.in_([data.document_a_id, data.document_b_id])
                )
            )
            await session.execute(delete(User).where(User.id == data.user_id))
            await session.commit()
        await engine.dispose()


async def test_search_returns_best_chunk_first(retrieval_data: RetrievalData, monkeypatch):
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "alpha",
            retrieval_data.user_id,
            k=2,
            session=session,
            hybrid=False,
            rerank=False,
        )

    assert len(results) == 2
    assert results[0].chunk.id == retrieval_data.chunk_a_id
    assert results[0].filename == "doc-a.txt"
    assert results[0].page == 3
    assert results[0].score == pytest.approx(1.0, abs=1e-6)
    assert retrieval_data.fake.queries == ["alpha"]


async def test_search_applies_similarity_threshold(
    retrieval_data: RetrievalData, monkeypatch
):
    monkeypatch.setattr(settings, "similarity_threshold", 0.7)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "alpha",
            retrieval_data.user_id,
            k=6,
            session=session,
            hybrid=False,
            rerank=False,
        )

    assert [result.chunk.id for result in results] == [retrieval_data.chunk_a_id]


async def test_search_is_isolated_by_user(retrieval_data: RetrievalData, monkeypatch):
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "alpha",
            retrieval_data.other_user_id,
            k=6,
            session=session,
            hybrid=False,
            rerank=False,
        )

    assert results == []


async def test_search_filters_by_document_ids(
    retrieval_data: RetrievalData, monkeypatch
):
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "alpha",
            retrieval_data.user_id,
            k=6,
            document_ids=[retrieval_data.document_b_id],
            session=session,
            hybrid=False,
            rerank=False,
        )

    assert [result.chunk.id for result in results] == [retrieval_data.chunk_b_id]


async def test_search_rejects_invalid_k(retrieval_data: RetrievalData):
    with pytest.raises(ValueError, match="greater than or equal to 1"):
        await search(
            "alpha", retrieval_data.user_id, k=0, hybrid=False, rerank=False
        )


async def test_hybrid_search_adds_lexical_match(
    retrieval_data: RetrievalData, monkeypatch
):
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "gamma",
            retrieval_data.user_id,
            k=2,
            session=session,
            hybrid=True,
            rerank=False,
        )

    ids = {result.chunk.id for result in results}
    assert retrieval_data.chunk_c_id in ids
    assert retrieval_data.chunk_a_id in ids
    assert max(result.score for result in results) == pytest.approx(1.0)


async def test_hybrid_search_can_be_disabled(
    retrieval_data: RetrievalData, monkeypatch
):
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "gamma",
            retrieval_data.user_id,
            k=1,
            session=session,
            hybrid=False,
            rerank=False,
        )

    assert [result.chunk.id for result in results] == [retrieval_data.chunk_a_id]


async def test_rerank_reorders_candidates(
    retrieval_data: RetrievalData, monkeypatch
):
    class FakeReranker:
        async def score(self, query: str, passages: list[str]) -> list[float]:
            return [
                10.0 if "gamma" in passage else 0.0 if "alpha" in passage else -10.0
                for passage in passages
            ]

    monkeypatch.setattr(
        retrieval, "get_reranker", lambda model_name, batch_size: FakeReranker()
    )
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "gamma",
            retrieval_data.user_id,
            k=2,
            session=session,
            hybrid=True,
            rerank=True,
        )

    assert results[0].chunk.id == retrieval_data.chunk_c_id
    assert results[0].score > 0.99
    assert results[1].chunk.id == retrieval_data.chunk_a_id
    assert results[1].score == pytest.approx(0.5)


async def test_rerank_failure_falls_back_to_fusion(
    retrieval_data: RetrievalData, monkeypatch
):
    class BrokenReranker:
        async def score(self, query: str, passages: list[str]) -> list[float]:
            raise RuntimeError("model unavailable")

    monkeypatch.setattr(
        retrieval, "get_reranker", lambda model_name, batch_size: BrokenReranker()
    )
    monkeypatch.setattr(settings, "similarity_threshold", -0.1)

    async with retrieval_data.session_factory() as session:
        results = await search(
            "gamma",
            retrieval_data.user_id,
            k=2,
            session=session,
            hybrid=True,
            rerank=True,
        )

    assert len(results) == 2
    assert max(result.score for result in results) == pytest.approx(1.0)
