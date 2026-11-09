from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from uuid import UUID

from app.providers import ChatMessage, get_llm_provider
from app.schemas.rag import RagAnswer, RagSource
from app.services.retrieval import RetrievedChunk, search

logger = logging.getLogger(__name__)

NO_ANSWER = "Je ne sais pas d'après les documents fournis."

SYSTEM_PROMPT = (
    "Réponds uniquement à partir des extraits fournis. "
    "Cite avec [1], [2], ... le numéro de chaque extrait utilisé. "
    "Utilise des crochets ASCII pour les citations, par exemple [1], et non 【1】. "
    "Les extraits peuvent être hors sujet : ne réponds que si la réponse y figure "
    "explicitement. "
    "Si la réponse n'y figure pas, réponds exactement : "
    f"{NO_ANSWER} "
    "N'utilise aucune connaissance externe et n'invente rien. "
    "Réponds dans la langue de la question."
)

_CITATION_PATTERN = re.compile(r"\[(\d+)\]")
_FULLWIDTH_CITATION_PATTERN = re.compile(r"[【［]\s*(\d+)\s*[】］]")


def build_prompt(
    question: str,
    chunks: Sequence[RetrievedChunk],
    history: Sequence[ChatMessage] | None = None,
) -> list[ChatMessage]:
    """Build the chat messages sent to the LLM, with numbered excerpts."""
    excerpts = "\n\n".join(
        _format_excerpt(index, result)
        for index, result in enumerate(chunks, start=1)
    )
    user_prompt = f"Extraits :\n\n{excerpts}\n\nQuestion : {question}"

    messages: list[ChatMessage] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(
            {"role": message["role"], "content": message["content"]}
            for message in history
        )
    messages.append({"role": "user", "content": user_prompt})
    return messages


async def answer(
    question: str,
    user_id: UUID,
    *,
    history: Sequence[ChatMessage] | None = None,
    search_query: str | None = None,
    document_ids: Sequence[UUID] | None = None,
) -> RagAnswer:
    """Answer from the user's documents, or refuse when nothing is retrieved."""
    results = await search(
        search_query or question, user_id, document_ids=document_ids
    )
    if not results:
        logger.info("rag user_id=%s results=0 fallback=no_retrieval", user_id)
        return RagAnswer(answer=NO_ANSWER, sources=[])

    generated = await get_llm_provider().generate(
        build_prompt(question, results, history)
    )
    final_answer, sources = finalize_answer(generated, results)
    logger.info(
        "rag user_id=%s results=%d citations=%d",
        user_id,
        len(results),
        len(sources),
    )
    return RagAnswer(answer=final_answer, sources=sources)


def finalize_answer(
    text: str, results: Sequence[RetrievedChunk]
) -> tuple[str, list[RagSource]]:
    """Normalize the LLM output and keep only sources actually cited."""
    normalized = _normalize_citation_brackets(text.strip())
    if not normalized or _is_refusal(normalized):
        return NO_ANSWER, []

    cited = _extract_citations(normalized, max_index=len(results))
    sources = [
        RagSource(
            index=index,
            filename=results[index - 1].filename,
            page=results[index - 1].page,
            excerpt=results[index - 1].chunk.content,
            score=results[index - 1].score,
        )
        for index in cited
    ]
    return normalized, sources


def _format_excerpt(index: int, result: RetrievedChunk) -> str:
    page = str(result.page) if result.page is not None else "inconnue"
    return f"[{index}] Fichier : {result.filename} — Page : {page}\n{result.chunk.content.strip()}"


def _is_refusal(text: str) -> bool:
    return text.casefold().startswith("je ne sais pas")


def _normalize_citation_brackets(text: str) -> str:
    """Convert full-width citation brackets to ASCII so [n] parsing works."""
    return _FULLWIDTH_CITATION_PATTERN.sub(r"[\1]", text)


def _extract_citations(text: str, max_index: int) -> list[int]:
    cited: set[int] = set()
    for match in _CITATION_PATTERN.finditer(text):
        index = int(match.group(1))
        if 1 <= index <= max_index:
            cited.add(index)
    return sorted(cited)
