#!/usr/bin/env python3
"""Évalue le pipeline RAG de DocMind sur un corpus et un jeu de questions dédiés."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import mimetypes
import os
import random
import re
import statistics
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Sequence
from uuid import UUID, uuid4

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
    InternalServerError,
    RateLimitError,
)
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

EVAL_DIR = Path(__file__).resolve().parent


def _find_backend_dir() -> Path:
    configured = os.environ.get("DOCMIND_BACKEND_DIR")
    candidates = [Path(configured)] if configured else []
    candidates.extend([EVAL_DIR.parent / "backend", Path("/app")])
    for candidate in candidates:
        if (candidate / "app" / "__init__.py").is_file():
            return candidate
    raise SystemExit(
        "Backend introuvable. Lancez le script depuis le dépôt ou définissez "
        "DOCMIND_BACKEND_DIR."
    )


sys.path.insert(0, str(_find_backend_dir()))

from app.core.config import settings  # noqa: E402
from app.db.models import (  # noqa: E402
    Chunk,
    Conversation,
    Document,
    DocumentStatus,
    Message,
    User,
)
from app.db.session import SessionLocal  # noqa: E402
from app.providers.local_embeddings import LocalEmbeddings  # noqa: E402
from app.services.ingestion.chunking import chunk_pages  # noqa: E402
from app.services.ingestion.cleaning import clean_pages  # noqa: E402
from app.services.ingestion.extractors import extract  # noqa: E402
from app.services.rag import NO_ANSWER, build_prompt, finalize_answer  # noqa: E402
from app.services.retrieval import RetrievedChunk, search_by_vector  # noqa: E402

logger = logging.getLogger("docmind.evaluation")

QuestionType = Literal["dans_les_docs", "hors_sujet"]

DEFAULT_CONFIGS = (
    "avant,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=false,rerank=false",
    "hybride,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=true,rerank=false",
    "hybride_rerank,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,hybrid=true,rerank=true",
)

SUPPORTED_SUFFIXES = {".pdf", ".docx", ".txt", ".md"}


@dataclass(frozen=True)
class SourceRef:
    document: str
    page: int | None
    evidence: str


@dataclass(frozen=True)
class EvalQuestion:
    id: str
    question: str
    expected_answer: str
    kind: QuestionType
    sources: tuple[SourceRef, ...]


@dataclass(frozen=True)
class EvalConfig:
    name: str
    chunk_size: int
    chunk_overlap: int
    k: int
    threshold: float
    embedding_model: str
    hybrid_search: bool
    rerank: bool


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def add(self, other: "TokenUsage") -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.total_tokens += other.total_tokens


@dataclass(frozen=True)
class Completion:
    text: str
    usage: TokenUsage
    latency_ms: float


JUDGE_PROMPT = (
    "Tu es un évaluateur rigoureux de systèmes RAG. Tu reçois une question, "
    "la réponse attendue, les extraits fournis au système et la réponse produite. "
    "Évalue deux dimensions sur une échelle entière de 1 à 5.\n\n"
    "Fidélité (faithfulness) : chaque affirmation factuelle de la réponse doit être "
    "explicitement soutenue par les extraits fournis. 5 = entièrement soutenue et "
    "cohérente avec les citations ; 4 = soutenue avec une imprécision mineure ; "
    "3 = une partie importante n'est pas soutenue ou omise ; 2 = affirmations "
    "majeures non soutenues ; 1 = contradiction avec les extraits, connaissance "
    "externe, ou refus alors que la réponse figure dans les extraits.\n\n"
    "Pertinence (relevance) : la réponse traite-t-elle directement et complètement "
    "la question ? 5 = complète et ciblée ; 4 = correcte avec un détail mineur "
    "manquant ; 3 = partielle ou évasive ; 2 = largement hors sujet ; 1 = aucune "
    "réponse utile ou refus injustifié.\n\n"
    "Une réponse qui refuse alors que la réponse attendue est présente dans les "
    "extraits obtient 1 en fidélité et 1 en pertinence. Une réponse concise et "
    "exacte obtient 5 et 5. Ne récompense pas une réponse inventée.\n\n"
    "Réponds UNIQUEMENT avec un objet JSON valide, sans texte autour : "
    '{"faithfulness": <entier 1-5>, "relevance": <entier 1-5>, '
    '"justification": "<une ou deux phrases>"}'
)


class EvaluationError(RuntimeError):
    """Raised when the evaluation cannot run."""


class GroqClient:
    """Groq client with request spacing and exponential backoff on 429/5xx."""

    def __init__(
        self,
        api_key: str,
        *,
        timeout: float,
        max_retries: int,
        call_delay: float = 1.5,
        base_retry_delay: float = 2.0,
    ) -> None:
        if not api_key:
            raise EvaluationError(
                "GROQ_API_KEY est absente. Renseignez-la dans .env avant l'évaluation."
            )
        self._client = AsyncGroq(api_key=api_key, timeout=timeout, max_retries=0)
        self._max_retries = max_retries
        self._call_delay = max(0.0, call_delay)
        self._base_retry_delay = base_retry_delay
        self._last_call_started: float | None = None

    async def complete(
        self, messages: list[dict[str, str]], *, model: str, temperature: float
    ) -> Completion:
        delay = self._base_retry_delay
        api_seconds = 0.0

        for attempt in range(1, self._max_retries + 1):
            await self._throttle()
            attempt_started = time.perf_counter()
            try:
                completion = await self._client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    stream=False,
                )
                api_seconds += time.perf_counter() - attempt_started
                break
            except (
                RateLimitError,
                APIConnectionError,
                APITimeoutError,
                InternalServerError,
                APIStatusError,
            ) as exc:
                api_seconds += time.perf_counter() - attempt_started
                if not _is_retryable(exc) or attempt == self._max_retries:
                    raise
                logger.warning(
                    "Groq %s (tentative %d/%d), nouvelle tentative dans %.1fs",
                    type(exc).__name__,
                    attempt,
                    self._max_retries,
                    delay,
                )
                await asyncio.sleep(delay + random.uniform(0, delay * 0.25))
                delay *= 2
        else:
            raise EvaluationError("Échec Groq après toutes les tentatives.")

        latency_ms = api_seconds * 1000
        content = completion.choices[0].message.content or ""
        usage = completion.usage
        return Completion(
            text=content,
            usage=TokenUsage(
                prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
                completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
                total_tokens=int(getattr(usage, "total_tokens", 0) or 0),
            ),
            latency_ms=latency_ms,
        )

    async def _throttle(self) -> None:
        if self._last_call_started is not None:
            elapsed = time.monotonic() - self._last_call_started
            remaining = self._call_delay - elapsed
            if remaining > 0:
                await asyncio.sleep(remaining)
        self._last_call_started = time.monotonic()


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, (RateLimitError, APIConnectionError, APITimeoutError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code in {429, 500, 502, 503, 504}
    return False


def load_dataset(path: Path, corpus_documents: set[str]) -> list[EvalQuestion]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationError(f"Dataset illisible ({path}): {exc}") from exc

    raw_questions = payload.get("questions")
    if not isinstance(raw_questions, list):
        raise EvaluationError("dataset.json doit contenir une liste 'questions'.")

    questions: list[EvalQuestion] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_questions, start=1):
        if not isinstance(raw, dict):
            raise EvaluationError(f"Question #{index} invalide.")
        question_id = str(raw.get("id") or f"q{index:02d}")
        if question_id in seen_ids:
            raise EvaluationError(f"Identifiant de question dupliqué : {question_id}")
        seen_ids.add(question_id)

        kind = raw.get("type")
        if kind not in {"dans_les_docs", "hors_sujet"}:
            raise EvaluationError(
                f"{question_id}: type attendu 'dans_les_docs' ou 'hors_sujet'."
            )

        sources = tuple(
            SourceRef(
                document=str(source["document"]),
                page=source.get("page"),
                evidence=str(source["evidence"]),
            )
            for source in raw.get("sources", [])
        )
        if kind == "dans_les_docs" and not sources:
            raise EvaluationError(f"{question_id}: une question couverte doit citer une source.")
        for source in sources:
            if source.document not in corpus_documents:
                raise EvaluationError(
                    f"{question_id}: document source inconnu '{source.document}'."
                )
            if source.page is not None and source.page < 1:
                raise EvaluationError(f"{question_id}: page source invalide.")
            if not source.evidence.strip():
                raise EvaluationError(f"{question_id}: preuve source vide.")

        questions.append(
            EvalQuestion(
                id=question_id,
                question=str(raw["question"]).strip(),
                expected_answer=str(raw["expected_answer"]).strip(),
                kind=kind,
                sources=sources,
            )
        )

    if not 20 <= len(questions) <= 30:
        raise EvaluationError(
            f"Le dataset doit contenir entre 20 et 30 questions (reçu : {len(questions)})."
        )
    return questions


def parse_config(spec: str, default_embedding_model: str) -> EvalConfig:
    parts = [part.strip() for part in spec.split(",") if part.strip()]
    if not parts:
        raise EvaluationError("Configuration vide.")
    values: dict[str, str] = {}
    name: str | None = None
    for part in parts:
        if "=" not in part:
            if name is not None:
                raise EvaluationError(f"Configuration ambiguë : {spec}")
            name = part
            continue
        key, value = part.split("=", 1)
        values[key.strip()] = value.strip()

    name = values.pop("name", name)
    if not name:
        raise EvaluationError(f"Chaque configuration doit avoir un nom : {spec}")

    allowed = {
        "chunk_size",
        "chunk_overlap",
        "k",
        "threshold",
        "embedding_model",
        "hybrid",
        "rerank",
    }
    unknown = set(values) - allowed
    if unknown:
        raise EvaluationError(f"Clés de configuration inconnues : {', '.join(sorted(unknown))}")

    chunk_size = int(values.get("chunk_size", settings.chunk_size))
    chunk_overlap = int(values.get("chunk_overlap", settings.chunk_overlap))
    k = int(values.get("k", 6))
    threshold = float(values.get("threshold", settings.similarity_threshold))
    embedding_model = values.get("embedding_model", default_embedding_model)
    hybrid_search = _parse_bool(
        values.get("hybrid", str(settings.hybrid_search_enabled))
    )
    rerank = _parse_bool(values.get("rerank", str(settings.rerank_enabled)))

    if chunk_size <= 0:
        raise EvaluationError(f"{name}: chunk_size doit être positif.")
    if not 0 <= chunk_overlap < chunk_size:
        raise EvaluationError(f"{name}: 0 <= chunk_overlap < chunk_size requis.")
    if k < 1:
        raise EvaluationError(f"{name}: k doit être au moins 1.")
    if not 0.0 <= threshold <= 1.0:
        raise EvaluationError(f"{name}: threshold doit être entre 0 et 1.")

    return EvalConfig(
        name=name,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        k=k,
        threshold=threshold,
        embedding_model=embedding_model,
        hybrid_search=hybrid_search,
        rerank=rerank,
    )


def _parse_bool(value: str) -> bool:
    normalized = value.strip().casefold()
    if normalized in {"true", "1", "yes", "oui", "on"}:
        return True
    if normalized in {"false", "0", "no", "non", "off"}:
        return False
    raise EvaluationError(f"Valeur booléenne invalide : {value}")


def list_corpus(corpus_dir: Path) -> list[Path]:
    if not corpus_dir.is_dir():
        raise EvaluationError(f"Corpus introuvable : {corpus_dir}")
    files = sorted(
        path
        for path in corpus_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    )
    if not files:
        raise EvaluationError(f"Aucun document exploitable dans {corpus_dir}.")
    return files


async def index_corpus(
    session: AsyncSession,
    user_id: UUID,
    corpus: Sequence[Path],
    config: EvalConfig,
    provider: LocalEmbeddings,
) -> dict[str, int]:
    total_chunks = 0
    for path in corpus:
        pages = await asyncio.to_thread(extract, path)
        drafts = chunk_pages(
            clean_pages(pages),
            filename=path.name,
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
        )
        if not drafts:
            raise EvaluationError(f"{path.name} ne produit aucun chunk.")

        document = Document(
            user_id=user_id,
            filename=path.name,
            mime_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
            size=path.stat().st_size,
            status=DocumentStatus.INDEXED,
        )
        session.add(document)
        await session.flush()

        vectors = await provider.embed_documents([draft.content for draft in drafts])
        if len(vectors) != len(drafts):
            raise EvaluationError(f"Embeddings incomplets pour {path.name}.")
        wrong_dimensions = [len(vector) for vector in vectors if len(vector) != settings.embedding_dim]
        if wrong_dimensions:
            raise EvaluationError(
                f"{config.embedding_model} produit des vecteurs de dimension "
                f"{wrong_dimensions[0]} au lieu de EMBEDDING_DIM={settings.embedding_dim}. "
                "Utilisez un modèle de même dimension ou créez une migration dédiée."
            )

        session.add_all(
            [
                Chunk(
                    document_id=document.id,
                    content=draft.content,
                    page_number=draft.page_number,
                    chunk_index=draft.chunk_index,
                    embedding=vector,
                    chunk_metadata={"filename": draft.filename},
                )
                for draft, vector in zip(drafts, vectors, strict=True)
            ]
        )
        total_chunks += len(drafts)

    await session.commit()
    return {"documents": len(corpus), "chunks": total_chunks}


async def clear_user_documents(session: AsyncSession, user_id: UUID) -> None:
    document_ids = list(
        await session.scalars(select(Document.id).where(Document.user_id == user_id))
    )
    if document_ids:
        await session.execute(delete(Chunk).where(Chunk.document_id.in_(document_ids)))
        await session.execute(delete(Document).where(Document.id.in_(document_ids)))
    await session.commit()


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def _source_is_hit(source: SourceRef, results: Sequence[RetrievedChunk]) -> bool:
    evidence = _normalize(source.evidence)
    return any(
        result.filename == source.document
        and (source.page is None or result.page == source.page)
        and evidence in _normalize(result.chunk.content)
        for result in results
    )


def _recall_at(question: EvalQuestion, results: Sequence[RetrievedChunk], k: int) -> bool:
    if not question.sources:
        return False
    window = results[:k]
    return all(_source_is_hit(source, window) for source in question.sources)


def _build_judge_messages(
    question: EvalQuestion,
    results: Sequence[RetrievedChunk],
    answer: str,
) -> list[dict[str, str]]:
    if results:
        context = "\n\n".join(
            f"[{index}] Fichier : {result.filename} — Page : "
            f"{result.page if result.page is not None else 'inconnue'}\n"
            f"{result.chunk.content.strip()}"
            for index, result in enumerate(results, start=1)
        )
    else:
        context = "(aucun extrait pertinent)"

    user_prompt = (
        f"Question : {question.question}\n\n"
        f"Réponse attendue : {question.expected_answer}\n\n"
        f"Extraits fournis au système :\n{context}\n\n"
        f"Réponse du système : {answer}"
    )
    return [
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def _parse_judgement(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match is None:
        raise ValueError("Aucun objet JSON dans la réponse du juge.")
    payload = json.loads(match.group(0))
    faithfulness = int(round(float(payload["faithfulness"])))
    relevance = int(round(float(payload["relevance"])))
    if not 1 <= faithfulness <= 5 or not 1 <= relevance <= 5:
        raise ValueError("Scores du juge hors de l'échelle 1-5.")
    return {
        "faithfulness": faithfulness,
        "relevance": relevance,
        "justification": str(payload.get("justification", "")).strip(),
    }


async def _judge_answer(
    client: GroqClient,
    model: str,
    question: EvalQuestion,
    results: Sequence[RetrievedChunk],
    answer: str,
) -> tuple[dict[str, Any] | None, TokenUsage, str | None]:
    completion = await client.complete(
        _build_judge_messages(question, results, answer),
        model=model,
        temperature=0.0,
    )
    try:
        return _parse_judgement(completion.text), completion.usage, None
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        logger.warning("Juge illisible pour %s : %s", question.id, exc)
        return None, completion.usage, str(exc)


def _retrieved_payload(
    results: Sequence[RetrievedChunk], question: EvalQuestion
) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = []
    for result in results:
        payload.append(
            {
                "filename": result.filename,
                "page": result.page,
                "score": round(result.score, 4),
                "matches_expected_source": any(
                    source.document == result.filename
                    and (source.page is None or source.page == result.page)
                    and _normalize(source.evidence) in _normalize(result.chunk.content)
                    for source in question.sources
                ),
            }
        )
    return payload


async def run_configuration(
    session: AsyncSession,
    user_id: UUID,
    config: EvalConfig,
    questions: Sequence[EvalQuestion],
    corpus: Sequence[Path],
    embedding_provider: LocalEmbeddings,
    client: GroqClient,
    generator_model: str,
    judge_model: str,
) -> dict[str, Any]:
    logger.info("Configuration %s : indexation du corpus", config.name)
    await clear_user_documents(session, user_id)
    index_stats = await index_corpus(session, user_id, corpus, config, embedding_provider)
    logger.info(
        "Configuration %s : %d documents, %d chunks",
        config.name,
        index_stats["documents"],
        index_stats["chunks"],
    )

    records: list[dict[str, Any]] = []
    for question in questions:
        started = time.perf_counter()
        vector = await embedding_provider.embed_query(question.question)
        retrieved = await search_by_vector(
            question.question,
            vector,
            user_id,
            k=config.k,
            session=session,
            threshold=config.threshold,
            hybrid=config.hybrid_search,
            rerank=config.rerank,
        )

        generation_usage = TokenUsage()
        cited_sources: list[dict[str, Any]] = []
        if retrieved:
            completion = await client.complete(
                build_prompt(question.question, retrieved),
                model=generator_model,
                temperature=0.0,
            )
            answer_text, sources = finalize_answer(completion.text, retrieved)
            generation_usage = completion.usage
            cited_sources = [
                {
                    "filename": source.filename,
                    "page": source.page,
                    "score": round(source.score, 4),
                }
                for source in sources
            ]
        else:
            answer_text = NO_ANSWER

        latency_ms = (time.perf_counter() - started) * 1000
        is_refusal = answer_text.strip().casefold().startswith("je ne sais pas")

        judgement: dict[str, Any] | None = None
        judge_usage = TokenUsage()
        judge_error: str | None = None
        if question.kind == "dans_les_docs":
            judgement, judge_usage, judge_error = await _judge_answer(
                client, judge_model, question, retrieved, answer_text
            )

        record = {
            "id": question.id,
            "type": question.kind,
            "question": question.question,
            "expected_answer": question.expected_answer,
            "expected_sources": [asdict(source) for source in question.sources],
            "retrieved": _retrieved_payload(retrieved, question),
            "recall_at_1": (
                _recall_at(question, retrieved, 1)
                if question.kind == "dans_les_docs"
                else None
            ),
            "recall_at_3": (
                _recall_at(question, retrieved, 3)
                if question.kind == "dans_les_docs"
                else None
            ),
            "recall_at_k": (
                _recall_at(question, retrieved, config.k)
                if question.kind == "dans_les_docs"
                else None
            ),
            "answer": answer_text,
            "is_refusal": is_refusal,
            "refusal_correct": (is_refusal if question.kind == "hors_sujet" else None),
            "false_refusal": (is_refusal if question.kind == "dans_les_docs" else None),
            "cited_sources": cited_sources,
            "judge": judgement,
            "judge_error": judge_error,
            "latency_ms": round(latency_ms, 1),
            "generation_tokens": asdict(generation_usage),
            "judge_tokens": asdict(judge_usage),
        }
        records.append(record)
        logger.info(
            "%s/%s recall=%s refus=%s fidélité=%s pertinence=%s tokens=%d",
            config.name,
            question.id,
            record["recall_at_k"],
            is_refusal,
            judgement["faithfulness"] if judgement else "-",
            judgement["relevance"] if judgement else "-",
            generation_usage.total_tokens,
        )

    summary = _summarize(records, config, index_stats, generator_model, judge_model)
    return {
        "config": asdict(config),
        "index": index_stats,
        "summary": summary,
        "questions": records,
    }


def _mean(values: Sequence[float]) -> float | None:
    return round(statistics.fmean(values), 3) if values else None


def _rate(values: Sequence[bool]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def _percentile(values: Sequence[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * percentile)))
    return round(ordered[index], 1)


def _summarize(
    records: Sequence[dict[str, Any]],
    config: EvalConfig,
    index_stats: dict[str, int],
    generator_model: str,
    judge_model: str,
) -> dict[str, Any]:
    covered = [record for record in records if record["type"] == "dans_les_docs"]
    out_of_scope = [record for record in records if record["type"] == "hors_sujet"]
    faithfulness = [
        record["judge"]["faithfulness"]
        for record in covered
        if record["judge"] is not None
    ]
    relevance = [
        record["judge"]["relevance"]
        for record in covered
        if record["judge"] is not None
    ]
    generation_tokens = [record["generation_tokens"]["total_tokens"] for record in records]
    judge_tokens = [record["judge_tokens"]["total_tokens"] for record in records]
    latencies = [record["latency_ms"] for record in records]

    return {
        "config": config.name,
        "embedding_model": config.embedding_model,
        "generator_model": generator_model,
        "judge_model": judge_model,
        "questions": len(records),
        "questions_dans_les_docs": len(covered),
        "questions_hors_sujet": len(out_of_scope),
        "documents": index_stats["documents"],
        "chunks": index_stats["chunks"],
        "recall_at_1": _rate([bool(record["recall_at_1"]) for record in covered]),
        "recall_at_3": _rate([bool(record["recall_at_3"]) for record in covered]),
        "recall_at_k": _rate([bool(record["recall_at_k"]) for record in covered]),
        "faithfulness_mean": _mean(faithfulness),
        "faithfulness_judged": len(faithfulness),
        "relevance_mean": _mean(relevance),
        "relevance_judged": len(relevance),
        "refusal_accuracy": _rate(
            [bool(record["refusal_correct"]) for record in out_of_scope]
        ),
        "false_refusal_rate": _rate(
            [bool(record["false_refusal"]) for record in covered]
        ),
        "latency_mean_ms": _mean(latencies),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "generation_tokens_total": sum(generation_tokens),
        "generation_tokens_mean": _mean(generation_tokens),
        "judge_tokens_total": sum(judge_tokens),
        "judge_calls": sum(1 for tokens in judge_tokens if tokens > 0),
        "judge_errors": sum(1 for record in covered if record["judge_error"]),
    }


def _cell(value: Any, max_length: int | None = None) -> str:
    text = "" if value is None else str(value)
    text = text.replace("|", "\\|").replace("\n", " ")
    if max_length is not None and len(text) > max_length:
        text = text[: max_length - 1].rstrip() + "…"
    return text


def _fmt_rate(value: float | None) -> str:
    return "—" if value is None else f"{value:.0%}"


def _fmt_score(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def _fmt_number(value: float | None, decimals: int = 1) -> str:
    return "—" if value is None else f"{value:.{decimals}f}"


def _latency_description(report: dict[str, Any]) -> str:
    if report.get("latency_scope") == "retrieval_and_generation_no_backoff":
        return (
            "recherche (vectorielle, hybride et reranking local) et appels de génération, "
            "hors pauses volontaires et backoff de limitation de débit."
        )
    return (
        "recherche et génération mesurées de bout en bout, pauses de limitation de "
        "débit incluses."
    )


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Rapport d'évaluation DocMind",
        "",
        f"- Généré le : {report['generated_at']}",
        f"- Dataset : `{report['dataset']}`",
        f"- Corpus : `{report['corpus']}`",
        f"- Générateur : `{report['generator_model']}` (température 0)",
        f"- Juge : `{report['judge_model']}` (température 0)",
        f"- Pause entre appels : {report['call_delay_seconds']} s",
        "",
        "## Métriques",
        "",
        "- **Recall@k** : part des questions couvertes pour lesquelles le chunk attendu "
        "(document, page et preuve textuelle) figure dans le top k. Recall@1 et Recall@3 "
        "sont aussi reportés.",
        "- **Fidélité** : note moyenne du juge (1-5) vérifiant que chaque affirmation est "
        "soutenue par les extraits fournis.",
        "- **Pertinence** : note moyenne du juge (1-5) mesurant la réponse directe et "
        "complète à la question.",
        "- **Refus corrects** : part des questions hors sujet pour lesquelles le système "
        "répond « Je ne sais pas d'après les documents fournis. »",
        "- **Faux refus** : part des questions couvertes où le système refuse à tort.",
        f"- **Latence** : {_latency_description(report)}",
        "- **Tokens** : tokens de génération consommés ; les tokens du juge sont comptés "
        "séparément.",
        "",
        "## Comparaison des configurations",
        "",
        "| Configuration | Chunk | Overlap | k | Seuil | Embeddings | Hybride | Rerank | Recall@1 | Recall@3 | Recall@k | Fidélité | Pertinence | Refus corrects | Faux refus | Latence moy. | Tokens gén./question |",
        "|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for result in report["results"]:
        config = result["config"]
        summary = result["summary"]
        lines.append(
            "| "
            + " | ".join(
                [
                    _cell(config["name"]),
                    str(config["chunk_size"]),
                    str(config["chunk_overlap"]),
                    str(config["k"]),
                    f"{config['threshold']:.2f}",
                    _cell(config["embedding_model"]),
                    "oui" if config["hybrid_search"] else "non",
                    "oui" if config["rerank"] else "non",
                    _fmt_rate(summary["recall_at_1"]),
                    _fmt_rate(summary["recall_at_3"]),
                    _fmt_rate(summary["recall_at_k"]),
                    _fmt_score(summary["faithfulness_mean"]),
                    _fmt_score(summary["relevance_mean"]),
                    _fmt_rate(summary["refusal_accuracy"]),
                    _fmt_rate(summary["false_refusal_rate"]),
                    f"{_fmt_number(summary['latency_mean_ms'], 0)} ms",
                    _fmt_number(summary["generation_tokens_mean"], 0),
                ]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Détail par configuration",
            "",
        ]
    )

    for result in report["results"]:
        config = result["config"]
        summary = result["summary"]
        lines.extend(
            [
                f"### {config['name']}",
                "",
                f"- Index : {summary['documents']} documents, {summary['chunks']} chunks",
                f"- Recherche : {'hybride (vectoriel + plein texte)' if config['hybrid_search'] else 'vectorielle'}, "
                f"reranking {'activé' if config['rerank'] else 'désactivé'}",
                f"- Recall@k : {_fmt_rate(summary['recall_at_k'])} "
                f"({summary['questions_dans_les_docs']} questions couvertes)",
                f"- Refus corrects hors sujet : {_fmt_rate(summary['refusal_accuracy'])} "
                f"({summary['questions_hors_sujet']} questions)",
                f"- Fidélité moyenne : {_fmt_score(summary['faithfulness_mean'])} / 5 "
                f"sur {summary['faithfulness_judged']} réponses jugées",
                f"- Pertinence moyenne : {_fmt_score(summary['relevance_mean'])} / 5",
                f"- Latence moyenne : {_fmt_number(summary['latency_mean_ms'], 0)} ms "
                f"(p95 : {_fmt_number(summary['latency_p95_ms'], 0)} ms)",
                f"- Tokens de génération : {summary['generation_tokens_total']} au total, "
                f"{_fmt_number(summary['generation_tokens_mean'], 0)} par question",
                f"- Tokens du juge : {summary['judge_tokens_total']} "
                f"({summary['judge_calls']} appels)",
                "",
                "| ID | Type | Recall@k | Refus | Fid. | Pert. | Latence | Tokens | Question → réponse |",
                "|---|---|---:|---:|---:|---:|---:|---:|---|",
            ]
        )
        for record in result["questions"]:
            if record["type"] == "dans_les_docs":
                recall = "✓" if record["recall_at_k"] else "✗"
            else:
                recall = "—"
            judge = record["judge"] or {}
            answer = record["answer"]
            if len(answer) > 140:
                answer = answer[:139].rstrip() + "…"
            lines.append(
                "| "
                + " | ".join(
                    [
                        _cell(record["id"]),
                        "docs" if record["type"] == "dans_les_docs" else "hors sujet",
                        recall,
                        "oui" if record["is_refusal"] else "non",
                        str(judge.get("faithfulness", "—")),
                        str(judge.get("relevance", "—")),
                        f"{record['latency_ms']:.0f} ms",
                        str(record["generation_tokens"]["total_tokens"]),
                        _cell(f"{record['question']} → {answer}", 220),
                    ]
                )
                + " |"
            )
        lines.append("")

    lines.extend(
        [
            "## Reproductibilité",
            "",
            "```bash",
            report["command"],
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_reports(report: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    json_path = output_dir / f"eval-{stamp}.json"
    markdown_path = output_dir / f"eval-{stamp}.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    (output_dir / "latest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (output_dir / "latest.md").write_text(render_markdown(report), encoding="utf-8")
    return markdown_path, json_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Évaluation RAG DocMind : Recall@k, fidélité, pertinence, refus, latence et tokens.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--dataset", type=Path, default=EVAL_DIR / "dataset.json")
    parser.add_argument("--corpus", type=Path, default=EVAL_DIR / "corpus")
    parser.add_argument("--output-dir", type=Path, default=EVAL_DIR / "results")
    parser.add_argument(
        "--config",
        action="append",
        dest="configs",
        help=(
            "Configuration répétable, par exemple "
            "'avant,chunk_size=800,chunk_overlap=120,k=6,threshold=0.70,"
            "hybrid=false,rerank=false'. Clés : chunk_size, chunk_overlap, k, "
            "threshold, embedding_model, hybrid, rerank."
        ),
    )
    parser.add_argument(
        "--embedding-model",
        default=settings.embedding_model,
        help="Modèle d'embeddings par défaut (doit produire EMBEDDING_DIM dimensions).",
    )
    parser.add_argument("--generator-model", default=settings.groq_model)
    parser.add_argument(
        "--judge-model",
        default=os.environ.get("EVAL_JUDGE_MODEL", settings.groq_model),
        help="Modèle juge Groq (température 0).",
    )
    parser.add_argument("--call-delay", type=float, default=1.5)
    parser.add_argument("--max-retries", type=int, default=5)
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limite le nombre de questions (utile pour un test rapide).",
    )
    parser.add_argument(
        "--keep-data",
        action="store_true",
        help="Conserve l'utilisateur et les documents d'évaluation en base.",
    )
    parser.add_argument("--log-level", default="INFO")
    return parser


async def run(args: argparse.Namespace) -> tuple[Path, Path]:
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    corpus = list_corpus(args.corpus)
    corpus_names = {path.name for path in corpus}
    questions = load_dataset(args.dataset, corpus_names)
    if args.limit is not None:
        questions = questions[: max(0, args.limit)]

    spec_list = args.configs or list(DEFAULT_CONFIGS)
    configs = [parse_config(spec, args.embedding_model) for spec in spec_list]
    if len({config.name for config in configs}) != len(configs):
        raise EvaluationError("Les noms de configuration doivent être uniques.")

    logger.info(
        "Évaluation : %d questions, %d documents, %d configurations",
        len(questions),
        len(corpus),
        len(configs),
    )

    client = GroqClient(
        settings.groq_api_key,
        timeout=settings.groq_timeout_seconds,
        max_retries=args.max_retries,
        call_delay=args.call_delay,
    )
    embedding_providers: dict[str, LocalEmbeddings] = {}
    results: list[dict[str, Any]] = []
    user_id: UUID | None = None
    user_email = f"evaluation-{uuid4().hex[:10]}@docmind.local"
    keep_data = bool(args.keep_data)

    async with SessionLocal() as session:
        user = User(
            email=user_email,
            password_hash="evaluation-only",
        )
        session.add(user)
        await session.flush()
        user_id = user.id
        await session.commit()

        try:
            for config in configs:
                provider = embedding_providers.get(config.embedding_model)
                if provider is None:
                    provider = LocalEmbeddings(
                        model_name=config.embedding_model,
                        dimension=settings.embedding_dim,
                        batch_size=settings.embedding_batch_size,
                    )
                    embedding_providers[config.embedding_model] = provider
                results.append(
                    await run_configuration(
                        session,
                        user_id,
                        config,
                        questions,
                        corpus,
                        provider,
                        client,
                        args.generator_model,
                        args.judge_model,
                    )
                )
        except Exception:
            await session.rollback()
            raise
        finally:
            if not keep_data and user_id is not None:
                try:
                    await clear_user_documents(session, user_id)
                    conversation_ids = list(
                        await session.scalars(
                            select(Conversation.id).where(
                                Conversation.user_id == user_id
                            )
                        )
                    )
                    if conversation_ids:
                        await session.execute(
                            delete(Message).where(
                                Message.conversation_id.in_(conversation_ids)
                            )
                        )
                        await session.execute(
                            delete(Conversation).where(
                                Conversation.id.in_(conversation_ids)
                            )
                        )
                    await session.execute(delete(User).where(User.id == user_id))
                    await session.commit()
                except Exception:
                    await session.rollback()
                    logger.exception("Nettoyage des données d'évaluation impossible")
            elif keep_data:
                logger.info(
                    "Données conservées pour l'utilisateur %s (id=%s)",
                    user_email,
                    user_id,
                )

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset": str(args.dataset),
        "corpus": str(args.corpus),
        "generator_model": args.generator_model,
        "judge_model": args.judge_model,
        "call_delay_seconds": args.call_delay,
        "latency_scope": "retrieval_and_generation_no_backoff",
        "keep_data": keep_data,
        "evaluation_user_id": str(user_id) if keep_data else None,
        "questions_total": len(questions),
        "configs": [asdict(config) for config in configs],
        "results": results,
        "command": " ".join([Path(sys.argv[0]).name, *sys.argv[1:]]),
    }
    markdown_path, json_path = write_reports(report, args.output_dir)
    logger.info("Rapport Markdown : %s", markdown_path)
    logger.info("Rapport JSON : %s", json_path)
    return markdown_path, json_path


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except EvaluationError as exc:
        logger.error("%s", exc)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
