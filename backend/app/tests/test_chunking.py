import pytest

from app.services.ingestion.chunking import chunk_pages
from app.services.ingestion.extractors import PageText


def test_chunks_respect_max_size():
    text = ("DocMind repond uniquement a partir des documents. " * 100).strip()

    chunks = chunk_pages(
        [PageText(1, text)], "doc.txt", chunk_size=200, chunk_overlap=20
    )

    assert chunks
    assert all(len(chunk.content) <= 200 for chunk in chunks)


def _overlap(previous: str, current: str) -> int:
    for size in range(min(len(previous), len(current)), 0, -1):
        if previous.endswith(current[:size]):
            return size
    return 0


def test_consecutive_chunks_overlap():
    text = "abcdefghij" * 50

    chunks = chunk_pages(
        [PageText(1, text)], "doc.txt", chunk_size=100, chunk_overlap=20
    )

    assert len(chunks) >= 2
    for previous, current in zip(chunks, chunks[1:]):
        assert _overlap(previous.content, current.content) >= 20
        assert len(current.content) <= 100


def test_chunks_keep_metadata():
    pages = [
        PageText(1, "Premiere page avec du texte."),
        PageText(2, "Deuxieme page avec du texte."),
    ]

    chunks = chunk_pages(pages, "rapport.pdf", chunk_size=800, chunk_overlap=120)

    assert [chunk.page_number for chunk in chunks] == [1, 2]
    assert [chunk.chunk_index for chunk in chunks] == [0, 1]
    assert {chunk.filename for chunk in chunks} == {"rapport.pdf"}


def test_pages_are_split_independently():
    pages = [PageText(1, "A" * 150), PageText(2, "B" * 150)]

    chunks = chunk_pages(pages, "doc.pdf", chunk_size=100, chunk_overlap=10)

    assert all(set(chunk.content) == {"A"} for chunk in chunks if chunk.page_number == 1)
    assert all(set(chunk.content) == {"B"} for chunk in chunks if chunk.page_number == 2)


def test_invalid_overlap_raises():
    with pytest.raises(ValueError, match="chunk_overlap"):
        chunk_pages([PageText(1, "text")], "doc.txt", chunk_size=100, chunk_overlap=100)


def test_empty_pages_produce_no_chunks():
    assert (
        chunk_pages([PageText(1, "   ")], "doc.txt", chunk_size=100, chunk_overlap=10)
        == []
    )
