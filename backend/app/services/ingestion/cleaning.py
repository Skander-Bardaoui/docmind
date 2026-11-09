from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence

from app.services.ingestion.extractors import PageText

_LINE_HYPHEN = re.compile(r"(\w)-\n(\w)")
_HORIZONTAL_SPACES = re.compile(r"[ \t]+")
_EXTRA_BLANK_LINES = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    """Normalize whitespace, join hyphenated line breaks and collapse blank lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    dehyphenated = _LINE_HYPHEN.sub(r"\1\2", normalized)
    lines = [_HORIZONTAL_SPACES.sub(" ", line).strip() for line in dehyphenated.split("\n")]
    return _EXTRA_BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


def clean_pages(pages: Sequence[PageText]) -> list[PageText]:
    """Clean each page and remove headers/footers repeated across pages."""
    cleaned = [PageText(page.page_number, clean_text(page.text)) for page in pages]
    repeated = _repeated_edge_lines(cleaned)

    result: list[PageText] = []
    for page in cleaned:
        lines = page.text.splitlines()
        non_empty = [index for index, line in enumerate(lines) if line.strip()]
        edge_indexes = set(non_empty[:2] + non_empty[-2:])
        kept = [
            line
            for index, line in enumerate(lines)
            if not (index in edge_indexes and line in repeated)
        ]
        text = _EXTRA_BLANK_LINES.sub("\n\n", "\n".join(kept)).strip()
        if text:
            result.append(PageText(page.page_number, text))
    return result


def _repeated_edge_lines(pages: Sequence[PageText]) -> set[str]:
    if len(pages) < 2:
        return set()

    counts: Counter[str] = Counter()
    for page in pages:
        lines = [line for line in page.text.splitlines() if line.strip()]
        for line in set(lines[:2] + lines[-2:]):
            counts[line] += 1

    threshold = max(2, math.ceil(len(pages) / 2))
    return {line for line, count in counts.items() if count >= threshold}
