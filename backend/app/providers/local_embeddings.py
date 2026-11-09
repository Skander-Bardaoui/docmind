from __future__ import annotations

import asyncio
import threading
from typing import Any

from app.providers.base import EmbeddingProvider, ProviderConfigurationError


class LocalEmbeddings(EmbeddingProvider):
    """sentence-transformers embeddings executed outside the event loop."""

    def __init__(self, model_name: str, dimension: int, batch_size: int = 32) -> None:
        self._model_name = model_name
        self._dimension = dimension
        self._batch_size = batch_size
        is_e5 = "e5" in model_name.lower()
        self._query_prefix = "query: " if is_e5 else ""
        self._passage_prefix = "passage: " if is_e5 else ""
        self._model: Any | None = None
        self._model_lock = threading.Lock()

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        prefixed = [f"{self._passage_prefix}{text}" for text in texts]
        return await self._encode_in_executor(prefixed)

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self._encode_in_executor([f"{self._query_prefix}{text}"])
        return vectors[0]

    async def _encode_in_executor(self, texts: list[str]) -> list[list[float]]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._encode, texts)

    def _encode(self, texts: list[str]) -> list[list[float]]:
        model = self._get_model()
        vectors = model.encode(
            texts,
            batch_size=self._batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [[float(value) for value in vector] for vector in vectors]

    def _get_model(self) -> Any:
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    model = self._load_model()
                    dimension_getter = getattr(model, "get_embedding_dimension", None)
                    actual = (
                        dimension_getter()
                        if dimension_getter
                        else model.get_sentence_embedding_dimension()
                    )
                    if actual != self._dimension:
                        raise ProviderConfigurationError(
                            f"{self._model_name} produces {actual}-dim vectors but "
                            f"EMBEDDING_DIM={self._dimension}. Update EMBEDDING_DIM, "
                            "create a new migration and reindex every document."
                        )
                    self._model = model
        return self._model

    def _load_model(self) -> Any:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(self._model_name)
