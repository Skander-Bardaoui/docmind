from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.api.chat as chat_api
import app.services.chat as chat_service
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.models import Chunk, Conversation, Message, MessageRole, User
from app.db.session import get_session
from app.main import app
from app.schemas.rag import RagAnswer, RagSource
from app.services.retrieval import RetrievedChunk

pytestmark = pytest.mark.integration


class FakeLLM:
    def __init__(self) -> None:
        self.rewrite = "Question reformulée ?"
        self.answer = "La réponse [1]."
        self.tokens = ["La ", "réponse ", "est là [1]."]
        self.generate_calls: list[list[dict]] = []
        self.stream_calls = 0

    async def generate(self, messages: list[dict]) -> str:
        self.generate_calls.append(messages)
        if messages[0]["content"] == chat_service.REFORMULATION_PROMPT:
            return self.rewrite
        return self.answer

    async def stream(self, messages: list[dict]):
        self.stream_calls += 1
        for token in self.tokens:
            yield token


@dataclass
class ChatHarness:
    client: AsyncClient
    session_factory: async_sessionmaker
    user_id: UUID
    llm: FakeLLM


@pytest.fixture
async def chat_client(monkeypatch) -> AsyncIterator[ChatHarness]:
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    user_id = uuid4()

    user = User(
        id=user_id,
        email=f"chat-{uuid4().hex}@example.com",
        password_hash="not-used",
    )
    async with factory() as session:
        session.add(user)
        await session.commit()
        await session.refresh(user)

    async def override_get_session() -> AsyncIterator:
        async with factory() as session:
            yield session

    fake_llm = FakeLLM()
    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(chat_api, "SessionLocal", factory)
    monkeypatch.setattr(chat_service, "get_llm_provider", lambda: fake_llm)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield ChatHarness(
            client=client,
            session_factory=factory,
            user_id=user_id,
            llm=fake_llm,
        )

    app.dependency_overrides.clear()
    async with factory() as session:
        await session.execute(
            delete(Conversation).where(Conversation.user_id == user_id)
        )
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()
    await engine.dispose()


def _patch_answer(monkeypatch) -> list[dict]:
    captured: list[dict] = []

    async def fake_answer(question: str, user_id: UUID, **kwargs):
        captured.append({"question": question, "user_id": user_id, **kwargs})
        return RagAnswer(
            answer="La réponse [1].",
            sources=[
                RagSource(
                    index=1,
                    filename="guide.txt",
                    page=3,
                    excerpt="extrait",
                    score=0.9,
                )
            ],
        )

    monkeypatch.setattr(chat_api, "answer", fake_answer)
    return captured


def test_conversation_title_truncates_long_question():
    title = chat_service.conversation_title("mot " * 60)

    assert title.startswith("mot mot")
    assert title.endswith("…")
    assert len(title) <= chat_service.TITLE_MAX_LENGTH


async def test_chat_multi_turn_reformulates_follow_up(chat_client: ChatHarness, monkeypatch):
    captured = _patch_answer(monkeypatch)
    chat_client.llm.rewrite = "Quel est le chevauchement du découpage ?"
    document_id = uuid4()

    first = await chat_client.client.post(
        "/chat",
        json={
            "message": "Quelle est la taille cible du découpage ?",
            "document_ids": [str(document_id)],
        },
    )

    assert first.status_code == 200
    first_payload = first.json()
    conversation_id = first_payload["conversation_id"]
    assert first_payload["answer"] == "La réponse [1]."
    assert first_payload["sources"][0]["filename"] == "guide.txt"
    assert captured[0]["search_query"] == "Quelle est la taille cible du découpage ?"
    assert captured[0]["history"] == []
    assert captured[0]["document_ids"] == [document_id]

    listing = await chat_client.client.get("/conversations")
    assert [item["id"] for item in listing.json()] == [conversation_id]
    assert listing.json()[0]["title"] == "Quelle est la taille cible du découpage ?"

    second = await chat_client.client.post(
        "/chat",
        json={"message": "Et le chevauchement ?", "conversation_id": conversation_id},
    )

    assert second.status_code == 200
    assert captured[1]["question"] == "Et le chevauchement ?"
    assert captured[1]["search_query"] == "Quel est le chevauchement du découpage ?"
    assert captured[1]["history"] == [
        {"role": "user", "content": "Quelle est la taille cible du découpage ?"},
        {"role": "assistant", "content": "La réponse [1]."},
    ]

    reformulation_calls = [
        call
        for call in chat_client.llm.generate_calls
        if call[0]["content"] == chat_service.REFORMULATION_PROMPT
    ]
    assert len(reformulation_calls) == 1
    assert reformulation_calls[0][-1]["content"] == "Question de suivi : Et le chevauchement ?"

    detail = await chat_client.client.get(f"/conversations/{conversation_id}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["title"] == "Quelle est la taille cible du découpage ?"
    assert [message["role"] for message in payload["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert [message["content"] for message in payload["messages"]][0::2] == [
        "Quelle est la taille cible du découpage ?",
        "Et le chevauchement ?",
    ]
    assert payload["messages"][1]["sources"][0]["filename"] == "guide.txt"
    assert payload["messages"][3]["sources"][0]["index"] == 1


async def test_chat_history_is_limited_to_six_messages(chat_client: ChatHarness, monkeypatch):
    captured = _patch_answer(monkeypatch)
    base = datetime.now(UTC) - timedelta(minutes=1)

    async with chat_client.session_factory() as session:
        conversation = Conversation(
            user_id=chat_client.user_id, title="Historique"
        )
        session.add(conversation)
        await session.flush()
        for turn in range(4):
            session.add(
                Message(
                    conversation_id=conversation.id,
                    role=MessageRole.USER,
                    content=f"question {turn}",
                    created_at=base + timedelta(seconds=turn * 2),
                )
            )
            session.add(
                Message(
                    conversation_id=conversation.id,
                    role=MessageRole.ASSISTANT,
                    content=f"réponse {turn}",
                    created_at=base + timedelta(seconds=turn * 2 + 1),
                )
            )
        await session.commit()
        conversation_id = conversation.id

    response = await chat_client.client.post(
        "/chat",
        json={
            "message": "Question finale",
            "conversation_id": str(conversation_id),
        },
    )

    assert response.status_code == 200
    history = captured[0]["history"]
    assert len(history) == 6
    assert [message["content"] for message in history] == [
        "question 1",
        "réponse 1",
        "question 2",
        "réponse 2",
        "question 3",
        "réponse 3",
    ]


async def test_chat_stream_emits_tokens_then_sources(chat_client: ChatHarness, monkeypatch):
    chat_client.llm.tokens = ["La ", "taille ", "est ", "800 [1]."]
    results = [
        RetrievedChunk(
            chunk=Chunk(
                content="Le découpage cible 800 caractères.",
                page_number=3,
                chunk_index=0,
            ),
            score=0.92,
            filename="guide.pdf",
            page=3,
        )
    ]

    async def fake_search(query: str, user_id: UUID, **kwargs):
        return results

    monkeypatch.setattr(chat_api, "search", fake_search)
    monkeypatch.setattr(chat_api, "get_llm_provider", lambda: chat_client.llm)

    async with chat_client.client.stream(
        "POST", "/chat/stream", json={"message": "Quelle est la taille cible ?"}
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join([part async for part in response.aiter_text()])

    assert body.count("event: token") == 4
    assert "event: sources" in body
    assert "guide.pdf" in body
    assert '"index": 1' in body

    listing = (await chat_client.client.get("/conversations")).json()
    assert len(listing) == 1

    detail = (
        await chat_client.client.get(f"/conversations/{listing[0]['id']}")
    ).json()
    assert [message["role"] for message in detail["messages"]] == [
        "user",
        "assistant",
    ]
    assistant = detail["messages"][1]
    assert assistant["content"] == "La taille est 800 [1]."
    assert assistant["sources"][0]["filename"] == "guide.pdf"
    assert assistant["sources"][0]["page"] == 3


async def test_delete_conversation_removes_messages(chat_client: ChatHarness, monkeypatch):
    _patch_answer(monkeypatch)

    created = await chat_client.client.post(
        "/chat", json={"message": "À supprimer"}
    )
    assert created.status_code == 200
    conversation_id = created.json()["conversation_id"]

    deletion = await chat_client.client.delete(
        f"/conversations/{conversation_id}"
    )
    assert deletion.status_code == 204
    assert (
        await chat_client.client.get(f"/conversations/{conversation_id}")
    ).status_code == 404
    assert (await chat_client.client.get("/conversations")).json() == []

    async with chat_client.session_factory() as session:
        remaining = await session.scalar(
            select(func.count(Message.id)).where(
                Message.conversation_id == UUID(conversation_id)
            )
        )
    assert remaining == 0
