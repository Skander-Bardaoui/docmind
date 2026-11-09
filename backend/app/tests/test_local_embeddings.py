import asyncio

import pytest

from app.providers.base import ProviderConfigurationError
from app.providers.local_embeddings import LocalEmbeddings


class FakeModel:
    def __init__(self, dimension: int = 4) -> None:
        self.dimension = dimension
        self.inputs: list[list[str]] = []
        self.kwargs: dict = {}

    def get_sentence_embedding_dimension(self) -> int:
        return self.dimension

    def encode(self, texts, **kwargs):
        self.inputs.append(list(texts))
        self.kwargs = kwargs
        return [[0.1, 0.2, 0.3, 0.4] for _ in texts]


def make_provider(
    model_name: str = "intfloat/multilingual-e5-base", dimension: int = 4
) -> tuple[LocalEmbeddings, FakeModel]:
    provider = LocalEmbeddings(model_name=model_name, dimension=dimension, batch_size=8)
    model = FakeModel(dimension)
    provider._model = model
    return provider, model


def test_e5_documents_use_passage_prefix():
    provider, model = make_provider()

    vectors = asyncio.run(provider.embed_documents(["alpha", "beta"]))

    assert model.inputs == [["passage: alpha", "passage: beta"]]
    assert vectors == [[0.1, 0.2, 0.3, 0.4], [0.1, 0.2, 0.3, 0.4]]
    assert model.kwargs["batch_size"] == 8
    assert model.kwargs["normalize_embeddings"] is True
    assert model.kwargs["show_progress_bar"] is False


def test_e5_query_uses_query_prefix():
    provider, model = make_provider()

    vector = asyncio.run(provider.embed_query("question"))

    assert model.inputs == [["query: question"]]
    assert vector == [0.1, 0.2, 0.3, 0.4]


def test_non_e5_model_has_no_prefix():
    provider, model = make_provider(model_name="sentence-transformers/all-MiniLM-L6-v2")

    asyncio.run(provider.embed_documents(["alpha"]))

    assert model.inputs == [["alpha"]]


def test_empty_documents_do_not_call_model():
    provider, model = make_provider()

    assert asyncio.run(provider.embed_documents([])) == []
    assert model.inputs == []


def test_dimension_mismatch_raises():
    provider = LocalEmbeddings(model_name="fake-model", dimension=768, batch_size=8)
    provider._load_model = lambda: FakeModel(dimension=4)

    with pytest.raises(ProviderConfigurationError, match="EMBEDDING_DIM=768"):
        asyncio.run(provider.embed_query("hello"))
