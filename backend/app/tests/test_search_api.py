from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.models import Chunk, Document, User
from app.db.session import get_session
from app.main import app
from app.services import retrieval

pytestmark = pytest.mark.integration


def _unit_vector(index: int) -> list[float]:
    vector = [0.0] * settings.embedding_dim
    vector[index] = 1.0
    return vector


class FakeEmbeddings:
    async def embed_query(self, text: str) -> list[float]:
        return _unit_vector(0)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [_unit_vector(0) for _ in texts]


@dataclass
class SearchHarness:
    client: AsyncClient
    session_factory: async_sessionmaker
    document_id: UUID
    chunk_id: UUID


@pytest.fixture
async def search_api(monkeypatch) -> AsyncIterator[SearchHarness]:
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(retrieval, "get_embedding_provider", FakeEmbeddings)
    monkeypatch.setattr(settings, "hybrid_search_enabled", False)
    monkeypatch.setattr(settings, "rerank_enabled", False)

    user = User(
        email=f"test-search-{uuid4().hex}@example.com",
        password_hash="not-used",
    )
    async with factory() as session:
        session.add(user)
        await session.flush()

        document = Document(
            user_id=user.id,
            filename="test-search.txt",
            mime_type="text/plain",
            size=10,
        )
        session.add(document)
        await session.flush()
        chunk = Chunk(
            document_id=document.id,
            content="Le passage pertinent parle des vecteurs de recherche.",
            page_number=2,
            chunk_index=0,
            embedding=_unit_vector(0),
        )
        session.add(chunk)
        await session.commit()

        document_id = document.id
        chunk_id = chunk.id

    async def override_get_session() -> AsyncIterator:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = lambda: user
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield SearchHarness(
            client=client,
            session_factory=factory,
            document_id=document_id,
            chunk_id=chunk_id,
        )

    app.dependency_overrides.clear()
    async with factory() as session:
        await session.execute(
            delete(Document).where(Document.filename.like("test-search%"))
        )
        await session.execute(
            delete(User).where(User.email.like("test-search-%@example.com"))
        )
        await session.commit()
    await engine.dispose()


async def test_search_endpoint_returns_scored_passages(search_api: SearchHarness):
    response = await search_api.client.get(
        "/search", params={"q": "vecteurs de recherche"}
    )

    assert response.status_code == 200
    results = response.json()
    assert len(results) == 1
    result = results[0]
    assert result["chunk_id"] == str(search_api.chunk_id)
    assert result["document_id"] == str(search_api.document_id)
    assert result["filename"] == "test-search.txt"
    assert result["page_number"] == 2
    assert "vecteurs" in result["content"]
    assert result["score"] == pytest.approx(1.0, abs=1e-6)


async def test_search_endpoint_filters_document_ids(search_api: SearchHarness):
    matching = await search_api.client.get(
        "/search",
        params={"q": "vecteurs", "document_ids": str(search_api.document_id)},
    )
    assert matching.status_code == 200
    assert len(matching.json()) == 1

    other = await search_api.client.get(
        "/search",
        params={
            "q": "vecteurs",
            "document_ids": "00000000-0000-0000-0000-0000000000ff",
        },
    )
    assert other.status_code == 200
    assert other.json() == []


async def test_search_endpoint_rejects_blank_query(search_api: SearchHarness):
    response = await search_api.client.get("/search", params={"q": "   "})

    assert response.status_code == 400
