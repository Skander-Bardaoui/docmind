from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import enforce_chat_rate_limit, get_current_user
from app.db.models import User
from app.db.session import SessionLocal, get_session
from app.providers import get_llm_provider
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat import (
    ConversationNotFoundError,
    prepare_turn,
    reformulate_question,
    save_assistant_message,
)
from app.services.rag import NO_ANSWER, answer, build_prompt, finalize_answer
from app.services.retrieval import search

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["chat"], dependencies=[Depends(enforce_chat_rate_limit)]
)


def _clean_message(message: str) -> str:
    cleaned = message.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message must not be empty.",
        )
    return cleaned


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ChatResponse:
    """Answer a question, creating the conversation when needed."""
    question = _clean_message(payload.message)
    try:
        conversation, history = await prepare_turn(
            session, user.id, payload.conversation_id, question
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    search_query = await reformulate_question(question, history)
    result = await answer(
        question,
        user.id,
        history=history,
        search_query=search_query,
        document_ids=payload.document_ids,
    )
    await save_assistant_message(
        session, conversation.id, result.answer, result.sources
    )
    return ChatResponse(
        conversation_id=conversation.id,
        answer=result.answer,
        sources=result.sources,
    )


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Stream the answer as SSE tokens, then send the cited sources."""
    question = _clean_message(payload.message)
    return StreamingResponse(
        _stream_events(
            question, user.id, payload.conversation_id, payload.document_ids
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _stream_events(
    question: str,
    user_id: UUID,
    conversation_id: UUID | None,
    document_ids: list[UUID] | None,
) -> AsyncIterator[str]:
    async with SessionLocal() as session:
        try:
            conversation, history = await prepare_turn(
                session, user_id, conversation_id, question
            )
        except ConversationNotFoundError:
            yield _sse("error", {"detail": "Conversation not found."})
            return

        try:
            search_query = await reformulate_question(question, history)
            results = await search(
                search_query, user_id, document_ids=document_ids
            )
        except Exception:
            logger.exception("Chat retrieval failed")
            yield _sse("error", {"detail": "Retrieval failed."})
            return

        if not results:
            await save_assistant_message(
                session, conversation.id, NO_ANSWER, []
            )
            yield _sse("token", {"token": NO_ANSWER})
            yield _sse(
                "sources",
                {
                    "conversation_id": str(conversation.id),
                    "answer": NO_ANSWER,
                    "sources": [],
                },
            )
            return

        pieces: list[str] = []
        try:
            async for token in get_llm_provider().stream(
                build_prompt(question, results, history)
            ):
                pieces.append(token)
                yield _sse("token", {"token": token})
        except Exception:
            logger.exception("Chat generation failed")
            yield _sse("error", {"detail": "Generation failed."})
            return

        final_answer, sources = finalize_answer("".join(pieces), results)
        await save_assistant_message(
            session, conversation.id, final_answer, sources
        )
        yield _sse(
            "sources",
            {
                "conversation_id": str(conversation.id),
                "answer": final_answer,
                "sources": [source.model_dump() for source in sources],
            },
        )
