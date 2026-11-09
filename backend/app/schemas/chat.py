from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.rag import RagSource


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    document_ids: list[UUID] | None = None


class ChatResponse(BaseModel):
    conversation_id: UUID
    answer: str
    sources: list[RagSource]
