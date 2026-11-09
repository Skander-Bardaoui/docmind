from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.core.config import settings
from app.services.ingestion.extractors import PageText

_SEPARATOR_CUTS = (
    ("\n\n", 2),
    ("\n", 1),
    (". ", 2),
    ("! ", 2),
    ("? ", 2),
    (" ", 1),
)
_WORD_SNAP_TOLERANCE = 30


@dataclass(frozen=True)
class ChunkDraft:
    content: str
    page_number: int
    chunk_index: int
    filename: str


def chunk_pages(
    pages: Sequence[PageText],
    filename: str,
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[ChunkDraft]:
    """Split each page recursively while keeping citation metadata on every chunk."""
    size = settings.chunk_size if chunk_size is None else chunk_size
    overlap = settings.chunk_overlap if chunk_overlap is None else chunk_overlap

    if size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("chunk_overlap must satisfy 0 <= chunk_overlap < chunk_size")

    chunks: list[ChunkDraft] = []
    for page in pages:
        if not page.text.strip():
            continue
        for content in _split_text(page.text, size, overlap):
            chunks.append(
                ChunkDraft(
                    content=content,
                    page_number=page.page_number,
                    chunk_index=len(chunks),
                    filename=filename,
                )
            )
    return chunks


def _split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split text on paragraph, line, sentence, word then character boundaries."""
    chunks: list[str] = []
    start = 0
    total = len(text)

    while start < total:
        hard_end = min(start + chunk_size, total)
        end = (
            hard_end
            if hard_end == total
            else _find_boundary(text, start, hard_end, chunk_size)
        )
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= total:
            break
        start = _next_start(text, end, chunk_overlap, start)

    return chunks


def _find_boundary(text: str, start: int, hard_end: int, chunk_size: int) -> int:
    minimum = start + max(1, chunk_size // 2)
    for separator, offset in _SEPARATOR_CUTS:
        index = text.rfind(separator, minimum, hard_end)
        if index != -1:
            return index + offset
    return hard_end


def _next_start(text: str, cut: int, overlap: int, previous_start: int) -> int:
    start = max(cut - overlap, previous_start + 1)
    if overlap == 0:
        return start

    floor = max(previous_start + 1, start - _WORD_SNAP_TOLERANCE)
    while start > floor and not text[start - 1].isspace():
        start -= 1
    return start
