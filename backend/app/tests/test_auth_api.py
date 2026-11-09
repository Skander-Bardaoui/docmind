from __future__ import annotations

import shutil
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.api.documents as documents_api
from app.api.dependencies import auth_rate_limiter
from app.core.config import settings
from app.db.models import Conversation, Document, User
from app.db.session import get_session
from app.main import app
from app.services.ingestion.pipeline import document_file_path

pytestmark = pytest.mark.integration

PASSWORD = "mot-de-passe-solide"


@dataclass
class AuthHarness:
    client: AsyncClient
    session_factory: async_sessionmaker


async def _purge_auth_users(session_factory: async_sessionmaker) -> None:
    async with session_factory() as session:
        users = (
            await session.execute(
                select(User).where(User.email.like("auth-%@example.com"))
            )
        ).scalars().all()
        user_ids = [user.id for user in users]
        if not user_ids:
            return

        documents = (
            await session.execute(
                select(Document).where(Document.user_id.in_(user_ids))
            )
        ).scalars().all()
        for document in documents:
            shutil.rmtree(
                document_file_path(document.id, document.filename).parent,
                ignore_errors=True,
            )

        await session.execute(
            delete(Conversation).where(Conversation.user_id.in_(user_ids))
        )
        await session.execute(delete(Document).where(Document.user_id.in_(user_ids)))
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.commit()


@pytest.fixture
async def auth_api(monkeypatch) -> AsyncIterator[AuthHarness]:
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    auth_rate_limiter.reset()

    async def override_get_session() -> AsyncIterator:
        async with factory() as session:
            yield session

    async def fake_index_document(document_id) -> None:
        return None

    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr(documents_api, "index_document", fake_index_document)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield AuthHarness(client=client, session_factory=factory)

    app.dependency_overrides.clear()
    await _purge_auth_users(factory)
    auth_rate_limiter.reset()
    await engine.dispose()


async def _register(
    api: AuthHarness, email: str | None = None
) -> tuple[str, dict]:
    email = email or f"auth-{uuid4().hex}@example.com"
    response = await api.client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["access_token"], payload


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_register_login_and_me(auth_api: AuthHarness):
    email = f"auth-{uuid4().hex}@example.com"
    token, payload = await _register(auth_api, email.upper())

    assert payload["token_type"] == "bearer"
    assert payload["expires_in"] == settings.access_token_expire_minutes * 60
    assert payload["user"]["email"] == email
    assert "password_hash" not in payload["user"]

    me = await auth_api.client.get("/auth/me", headers=_auth(token))
    assert me.status_code == 200
    assert me.json()["email"] == email

    login = await auth_api.client.post(
        "/auth/login",
        json={"email": email.upper(), "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == payload["user"]["id"]

    wrong = await auth_api.client.post(
        "/auth/login",
        json={"email": email, "password": "mauvais-mot-de-passe"},
    )
    assert wrong.status_code == 401

    async with auth_api.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        assert user.password_hash != PASSWORD
        assert user.password_hash.startswith("$argon2")


async def test_register_rejects_duplicate_email(auth_api: AuthHarness):
    email = f"auth-{uuid4().hex}@example.com"
    await _register(auth_api, email)

    duplicate = await auth_api.client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD},
    )

    assert duplicate.status_code == 409


async def test_register_rejects_short_password(auth_api: AuthHarness):
    response = await auth_api.client.post(
        "/auth/register",
        json={"email": f"auth-{uuid4().hex}@example.com", "password": "court"},
    )

    assert response.status_code == 422


async def test_protected_routes_require_a_valid_token(auth_api: AuthHarness):
    assert (await auth_api.client.get("/documents")).status_code == 401
    assert (
        await auth_api.client.get(
            "/documents", headers={"Authorization": "Bearer pas-un-jwt"}
        )
    ).status_code == 401

    expired = jwt.encode(
        {
            "sub": str(uuid4()),
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert (
        await auth_api.client.get("/documents", headers=_auth(expired))
    ).status_code == 401
    assert (await auth_api.client.get("/search", params={"q": "test"})).status_code == 401
    assert (
        await auth_api.client.get("/conversations", headers={"Authorization": "Bearer"})
    ).status_code == 401
    assert (
        await auth_api.client.post("/chat", json={"message": "Bonjour"})
    ).status_code == 401
    assert (
        await auth_api.client.post("/chat/stream", json={"message": "Bonjour"})
    ).status_code == 401


async def test_health_stays_public(auth_api: AuthHarness):
    response = await auth_api.client.get("/health")

    assert response.status_code == 200


async def test_cross_user_data_is_invisible(auth_api: AuthHarness):
    token_a, payload_a = await _register(auth_api)
    token_b, _ = await _register(auth_api)
    user_a_id = payload_a["user"]["id"]

    upload = await auth_api.client.post(
        "/documents",
        headers=_auth(token_a),
        files={"file": ("auth-isolation.txt", b"Contenu prive.", "text/plain")},
    )
    assert upload.status_code == 202
    document_id = upload.json()["id"]

    own_list = await auth_api.client.get("/documents", headers=_auth(token_a))
    assert [item["id"] for item in own_list.json()] == [document_id]
    other_list = await auth_api.client.get("/documents", headers=_auth(token_b))
    assert other_list.json() == []

    assert (
        await auth_api.client.get(
            f"/documents/{document_id}", headers=_auth(token_b)
        )
    ).status_code == 404
    assert (
        await auth_api.client.delete(
            f"/documents/{document_id}", headers=_auth(token_b)
        )
    ).status_code == 404
    assert (
        await auth_api.client.get(
            f"/documents/{document_id}", headers=_auth(token_a)
        )
    ).status_code == 200

    async with auth_api.session_factory() as session:
        conversation = Conversation(user_id=user_a_id, title="Conversation privée")
        session.add(conversation)
        await session.commit()
        await session.refresh(conversation)

    conversation_id = str(conversation.id)
    assert (
        await auth_api.client.get(
            f"/conversations/{conversation_id}", headers=_auth(token_b)
        )
    ).status_code == 404
    assert (
        await auth_api.client.delete(
            f"/conversations/{conversation_id}", headers=_auth(token_b)
        )
    ).status_code == 404
    assert (
        await auth_api.client.get("/conversations", headers=_auth(token_b))
    ).json() == []

    cross_chat = await auth_api.client.post(
        "/chat",
        headers=_auth(token_b),
        json={"message": "Suite de la conversation", "conversation_id": conversation_id},
    )
    assert cross_chat.status_code == 404

    own_detail = await auth_api.client.get(
        f"/conversations/{conversation_id}", headers=_auth(token_a)
    )
    assert own_detail.status_code == 200


async def test_auth_rate_limit_returns_429(auth_api: AuthHarness):
    email = f"auth-{uuid4().hex}@example.com"
    await _register(auth_api, email)

    auth_rate_limiter.reset()
    auth_rate_limiter.limit = 2
    try:
        for _ in range(2):
            response = await auth_api.client.post(
                "/auth/login",
                json={"email": email, "password": "mauvais"},
            )
            assert response.status_code == 401

        throttled = await auth_api.client.post(
            "/auth/login",
            json={"email": email, "password": "mauvais"},
        )
        assert throttled.status_code == 429
        assert "Retry-After" in throttled.headers
    finally:
        auth_rate_limiter.limit = settings.auth_rate_limit_per_minute
        auth_rate_limiter.reset()
