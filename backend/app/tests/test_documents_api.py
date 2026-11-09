import shutil
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.api.documents as documents_api
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.models import Chunk, Document, User
from app.db.session import get_session
from app.main import app
from app.services.ingestion.pipeline import document_file_path

FIXTURES = Path(__file__).parent / "fixtures"

pytestmark = pytest.mark.integration


@dataclass
class ApiHarness:
    client: AsyncClient
    session_factory: async_sessionmaker
    user: User
    indexed: list[UUID]


async def _purge_test_documents(session_factory: async_sessionmaker) -> None:
    async with session_factory() as session:
        documents = (
            await session.execute(
                select(Document).where(Document.filename.like("test-%"))
            )
        ).scalars().all()
        for document in documents:
            shutil.rmtree(
                document_file_path(document.id, document.filename).parent,
                ignore_errors=True,
            )
            await session.delete(document)
        await session.execute(
            delete(User).where(User.email.like("test-docs-%@example.com"))
        )
        await session.commit()


@pytest.fixture
async def api(monkeypatch) -> AsyncIterator[ApiHarness]:
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session() -> AsyncIterator:
        async with factory() as session:
            yield session

    indexed: list[UUID] = []
    user = User(
        email=f"test-docs-{uuid4().hex}@example.com", password_hash="not-used"
    )
    async with factory() as session:
        session.add(user)
        await session.commit()
        await session.refresh(user)

    async def fake_index_document(document_id: UUID) -> None:
        indexed.append(document_id)

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(documents_api, "index_document", fake_index_document)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield ApiHarness(
            client=client,
            session_factory=factory,
            user=user,
            indexed=indexed,
        )

    app.dependency_overrides.clear()
    await _purge_test_documents(factory)
    await engine.dispose()


async def test_upload_valid_pdf_creates_pending_document(api: ApiHarness):
    pdf_bytes = (FIXTURES / "sample.pdf").read_bytes()

    response = await api.client.post(
        "/documents",
        files={"file": ("test-upload.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["status"] == "pending"
    assert payload["filename"] == "test-upload.pdf"
    assert payload["mime_type"] == "application/pdf"
    assert payload["size"] == len(pdf_bytes)

    document_id = UUID(payload["id"])
    assert api.indexed == [document_id]

    stored = document_file_path(document_id, "test-upload.pdf")
    assert stored.is_file()
    assert stored.read_bytes() == pdf_bytes

    detail = await api.client.get(f"/documents/{document_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == payload["id"]

    listing = await api.client.get("/documents")
    assert listing.status_code == 200
    assert payload["id"] in {item["id"] for item in listing.json()}


async def test_upload_valid_pptx_creates_pending_document(api: ApiHarness):
    pptx_bytes = b"PK\x03\x04ppt-test"

    response = await api.client.post(
        "/documents",
        files={
            "file": (
                "test-upload.pptx",
                pptx_bytes,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        },
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["filename"] == "test-upload.pptx"
    assert (
        payload["mime_type"]
        == "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    )
    assert payload["size"] == len(pptx_bytes)
    assert api.indexed == [UUID(payload["id"])]


async def test_upload_rejects_forbidden_extension(api: ApiHarness):
    response = await api.client.post(
        "/documents",
        files={"file": ("test-malware.exe", b"MZ", "application/octet-stream")},
    )

    assert response.status_code == 415
    assert api.indexed == []


async def test_upload_rejects_too_large_file(api: ApiHarness, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    oversized = b"x" * (1024 * 1024 + 1)

    response = await api.client.post(
        "/documents",
        files={"file": ("test-too-big.txt", oversized, "text/plain")},
    )

    assert response.status_code == 413
    assert api.indexed == []

    async with api.session_factory() as session:
        count = await session.scalar(
            select(func.count(Document.id)).where(
                Document.filename == "test-too-big.txt"
            )
        )
    assert count == 0


async def test_delete_document_removes_file_row_and_chunks(api: ApiHarness):
    response = await api.client.post(
        "/documents",
        files={"file": ("test-delete.txt", b"Contenu de test.", "text/plain")},
    )
    assert response.status_code == 202
    document_id = UUID(response.json()["id"])
    stored = document_file_path(document_id, "test-delete.txt")
    assert stored.is_file()

    async with api.session_factory() as session:
        session.add(
            Chunk(
                document_id=document_id,
                content="extrait",
                page_number=1,
                chunk_index=0,
                embedding=[0.0] * settings.embedding_dim,
            )
        )
        await session.commit()

    deletion = await api.client.delete(f"/documents/{document_id}")
    assert deletion.status_code == 204
    assert not stored.exists()
    assert not stored.parent.exists()

    assert (await api.client.get(f"/documents/{document_id}")).status_code == 404
    assert (await api.client.delete(f"/documents/{document_id}")).status_code == 404

    async with api.session_factory() as session:
        chunks = await session.scalar(
            select(func.count(Chunk.id)).where(Chunk.document_id == document_id)
        )
        document = await session.get(Document, document_id)
    assert chunks == 0
    assert document is None


async def test_documents_are_isolated_by_user(api: ApiHarness):
    response = await api.client.post(
        "/documents",
        files={"file": ("test-isolation.txt", b"Contenu isole.", "text/plain")},
    )
    assert response.status_code == 202
    document_id = response.json()["id"]

    other_user = User(
        email=f"test-docs-{uuid4().hex}@example.com", password_hash="!"
    )
    async with api.session_factory() as session:
        session.add(other_user)
        await session.commit()
        await session.refresh(other_user)

    app.dependency_overrides[get_current_user] = lambda: other_user
    try:
        assert (
            await api.client.get(f"/documents/{document_id}")
        ).status_code == 404
        assert (await api.client.delete(f"/documents/{document_id}")).status_code == 404
        assert (await api.client.get("/documents")).json() == []
    finally:
        app.dependency_overrides.pop(get_current_user, None)
