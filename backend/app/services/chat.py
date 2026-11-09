from __future__ import annotations

import logging
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Message, MessageRole
from app.providers import ChatMessage, get_llm_provider
from app.schemas.rag import RagSource

logger = logging.getLogger(__name__)

HISTORY_LIMIT = 6
TITLE_MAX_LENGTH = 80

REFORMULATION_PROMPT = (
    "Reformule la question de suivi de l'utilisateur en une question autonome "
    "et précise, en t'appuyant sur l'historique de la conversation. "
    "Conserve la langue de la question. Ne réponds pas à la question : "
    "renvoie uniquement la question reformulée, sans préambule ni guillemets."
)


class ConversationNotFoundError(LookupError):
    """Raised when a conversation is missing or belongs to another user."""


def conversation_title(question: str) -> str:
    """Derive a short conversation title from the first question."""
    collapsed = " ".join(question.split())
    if len(collapsed) <= TITLE_MAX_LENGTH:
        return collapsed
    return collapsed[: TITLE_MAX_LENGTH - 1].rstrip() + "…"


async def load_history(
    session: AsyncSession, conversation_id: UUID
) -> list[ChatMessage]:
    """Return the last HISTORY_LIMIT messages, oldest first."""
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(HISTORY_LIMIT)
    )
    messages = list(result.scalars())
    return [
        {"role": message.role.value, "content": message.content}
        for message in reversed(messages)
    ]


async def reformulate_question(
    question: str, history: Sequence[ChatMessage]
) -> str:
    """Rewrite a follow-up into a standalone query using the conversation history."""
    if not history:
        return question

    messages: list[ChatMessage] = [
        {"role": "system", "content": REFORMULATION_PROMPT},
        *history,
        {"role": "user", "content": f"Question de suivi : {question}"},
    ]
    rewritten = (await get_llm_provider().generate(messages)).strip()
    return rewritten or question


async def prepare_turn(
    session: AsyncSession,
    user_id: UUID,
    conversation_id: UUID | None,
    question: str,
) -> tuple[Conversation, list[ChatMessage]]:
    """Load or create the conversation, save the user message, return history."""
    if conversation_id is None:
        conversation = Conversation(
            user_id=user_id, title=conversation_title(question)
        )
        session.add(conversation)
        await session.flush()
        history: list[ChatMessage] = []
    else:
        conversation = await session.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        if conversation is None:
            raise ConversationNotFoundError(
                f"Conversation {conversation_id} not found."
            )
        history = await load_history(session, conversation.id)

    session.add(
        Message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=question,
        )
    )
    await session.commit()
    return conversation, history


async def save_assistant_message(
    session: AsyncSession,
    conversation_id: UUID,
    content: str,
    sources: Sequence[RagSource],
) -> None:
    """Persist the assistant answer together with its cited sources."""
    session.add(
        Message(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content=content,
            sources=[source.model_dump() for source in sources],
        )
    )
    await session.commit()
