from uuid import UUID, uuid4

import pytest

from app.db.models import Chunk
from app.services import rag
from app.services.rag import NO_ANSWER, answer, build_prompt
from app.services.retrieval import RetrievedChunk


def _result(
    content: str, filename: str, page: int | None, score: float
) -> RetrievedChunk:
    chunk = Chunk(content=content, page_number=page, chunk_index=0)
    return RetrievedChunk(chunk=chunk, score=score, filename=filename, page=page)


class FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls: list[list[dict]] = []

    async def generate(self, messages: list[dict]) -> str:
        self.calls.append(messages)
        return self.reply

    async def stream(self, messages: list[dict]):
        yield self.reply


def _patch_search(monkeypatch, results: list[RetrievedChunk], captured: list):
    async def fake_search(question: str, user_id: UUID, **kwargs):
        captured.append((question, user_id))
        return results

    monkeypatch.setattr(rag, "search", fake_search)


def test_build_prompt_contains_rules_excerpts_and_question():
    chunks = [
        _result("Le découpage cible 800 caractères.", "guide.pdf", 3, 0.91),
        _result("Le chevauchement est de 120 caractères.", "annexe.txt", None, 0.84),
    ]
    history = [
        {"role": "user", "content": "Bonjour"},
        {"role": "assistant", "content": "Bonjour, comment puis-je aider ?"},
    ]

    messages = build_prompt("Quelle est la taille cible ?", chunks, history)

    assert [message["role"] for message in messages] == [
        "system",
        "user",
        "assistant",
        "user",
    ]
    system = messages[0]["content"]
    assert "Réponds uniquement à partir des extraits fournis." in system
    assert NO_ANSWER in system
    assert "Réponds dans la langue de la question." in system

    user_prompt = messages[-1]["content"]
    assert "[1] Fichier : guide.pdf — Page : 3" in user_prompt
    assert "[2] Fichier : annexe.txt — Page : inconnue" in user_prompt
    assert "Le découpage cible 800 caractères." in user_prompt
    assert "Question : Quelle est la taille cible ?" in user_prompt


async def test_answer_returns_fallback_without_calling_llm(monkeypatch):
    captured: list = []
    _patch_search(monkeypatch, [], captured)
    monkeypatch.setattr(
        rag,
        "get_llm_provider",
        lambda: (_ for _ in ()).throw(AssertionError("LLM must not be called")),
    )
    user_id = uuid4()

    result = await answer("Quelle est la capitale de l'Australie ?", user_id)

    assert result.answer == NO_ANSWER
    assert result.sources == []
    assert captured == [("Quelle est la capitale de l'Australie ?", user_id)]


async def test_answer_keeps_only_cited_sources(monkeypatch):
    results = [
        _result("Extrait un.", "guide.pdf", 1, 0.93),
        _result("La taille cible est de 800 caractères.", "guide.pdf", 3, 0.88),
        _result("Le chevauchement est de 120 caractères.", "annexe.txt", 2, 0.81),
    ]
    captured: list = []
    _patch_search(monkeypatch, results, captured)
    fake_llm = FakeLLM(
        "La taille cible est de 800 caractères [2]. "
        "Le chevauchement est de 120 caractères [3]."
    )
    monkeypatch.setattr(rag, "get_llm_provider", lambda: fake_llm)

    result = await answer("Quelle est la taille cible ?", uuid4())

    assert result.answer.startswith("La taille cible est de 800 caractères [2].")
    assert [source.index for source in result.sources] == [2, 3]
    assert result.sources[0].filename == "guide.pdf"
    assert result.sources[0].page == 3
    assert result.sources[0].excerpt == "La taille cible est de 800 caractères."
    assert result.sources[0].score == pytest.approx(0.88)
    assert result.sources[1].filename == "annexe.txt"

    assert len(fake_llm.calls) == 1
    sent = fake_llm.calls[0]
    assert sent[0]["role"] == "system"
    assert "[1] Fichier : guide.pdf — Page : 1" in sent[-1]["content"]


async def test_answer_deduplicates_and_drops_invalid_citations(monkeypatch):
    results = [
        _result("Extrait un.", "a.txt", 1, 0.9),
        _result("Extrait deux.", "b.txt", 2, 0.8),
    ]
    _patch_search(monkeypatch, results, [])
    fake_llm = FakeLLM("Voir [1], encore [1], et [9] qui n'existe pas.")
    monkeypatch.setattr(rag, "get_llm_provider", lambda: fake_llm)

    result = await answer("Question ?", uuid4())

    assert [source.index for source in result.sources] == [1]
    assert result.sources[0].filename == "a.txt"


async def test_answer_without_citations_has_no_sources(monkeypatch):
    _patch_search(monkeypatch, [_result("Extrait.", "a.txt", 1, 0.9)], [])
    monkeypatch.setattr(rag, "get_llm_provider", lambda: FakeLLM("Réponse sans citation."))

    result = await answer("Question ?", uuid4())

    assert result.answer == "Réponse sans citation."
    assert result.sources == []


async def test_answer_normalizes_fullwidth_citation_brackets(monkeypatch):
    _patch_search(monkeypatch, [_result("Extrait.", "a.txt", 1, 0.9)], [])
    monkeypatch.setattr(
        rag, "get_llm_provider", lambda: FakeLLM("La réponse est dans l'extrait 【1】.")
    )

    result = await answer("Question ?", uuid4())

    assert result.answer == "La réponse est dans l'extrait [1]."
    assert [source.index for source in result.sources] == [1]


async def test_answer_normalizes_llm_refusal(monkeypatch):
    _patch_search(monkeypatch, [_result("Extrait.", "a.txt", 1, 0.9)], [])
    monkeypatch.setattr(
        rag,
        "get_llm_provider",
        lambda: FakeLLM("Je ne sais pas d'après les documents fournis, désolé."),
    )

    result = await answer("Question absente ?", uuid4())

    assert result.answer == NO_ANSWER
    assert result.sources == []
