from __future__ import annotations

import asyncio
import logging
import threading
from functools import lru_cache
from typing import Any

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    """Local cross-encoder scoring query/passage pairs outside the event loop."""

    def __init__(self, model_name: str, batch_size: int = 16) -> None:
        self._model_name = model_name
        self._batch_size = batch_size
        self._model: Any | None = None
        self._model_lock = threading.Lock()

    async def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._score, query, passages)

    def _score(self, query: str, passages: list[str]) -> list[float]:
        model = self._get_model()
        pairs = [(query, passage) for passage in passages]
        raw_scores = model.predict(
            pairs,
            batch_size=self._batch_size,
            show_progress_bar=False,
        )
        values = raw_scores.tolist() if hasattr(raw_scores, "tolist") else raw_scores
        return [
            float(value[0] if isinstance(value, (list, tuple)) else value)
            for value in values
        ]

    def _get_model(self) -> Any:
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    logger.info("Loading reranker model %s", self._model_name)
                    self._model = self._load_model()
        return self._model

    def _load_model(self) -> Any:
        from sentence_transformers import CrossEncoder

        return CrossEncoder(self._model_name)


@lru_cache
def get_reranker(model_name: str, batch_size: int) -> CrossEncoderReranker:
    """Return a cached reranker for the configured model and batch size."""
    return CrossEncoderReranker(model_name=model_name, batch_size=batch_size)
