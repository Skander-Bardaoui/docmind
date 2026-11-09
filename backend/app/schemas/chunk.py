from typing import Any
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class ChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    content: str
    page_number: int | None
    chunk_index: int
    metadata: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata", "chunk_metadata")
    )
