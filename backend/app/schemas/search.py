from uuid import UUID

from pydantic import BaseModel


class SearchResultRead(BaseModel):
    chunk_id: UUID
    document_id: UUID
    filename: str
    page_number: int | None
    content: str
    score: float
