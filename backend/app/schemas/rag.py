from pydantic import BaseModel


class RagSource(BaseModel):
    index: int
    filename: str
    page: int | None
    excerpt: str
    score: float


class RagAnswer(BaseModel):
    answer: str
    sources: list[RagSource]
