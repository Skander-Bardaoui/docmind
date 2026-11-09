from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, TypeVar

from groq import APIConnectionError, AsyncGroq, RateLimitError

from app.providers.base import ChatMessage, LLMProvider, ProviderConfigurationError

logger = logging.getLogger(__name__)

DEFAULT_TEMPERATURE = 0.15
T = TypeVar("T")


class GroqLLM(LLMProvider):
    """Groq chat provider with exponential backoff on 429 and network errors."""

    def __init__(
        self,
        api_key: str | None,
        model: str,
        *,
        temperature: float = DEFAULT_TEMPERATURE,
        timeout: float = 30.0,
        max_retries: int = 4,
        retry_base_delay: float = 1.0,
    ) -> None:
        if not api_key:
            raise ProviderConfigurationError(
                "GROQ_API_KEY is missing. Set it in .env (see .env.example)."
            )
        self._model = model
        self._temperature = temperature
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._client = AsyncGroq(api_key=api_key, timeout=timeout, max_retries=0)

    async def generate(self, messages: list[ChatMessage]) -> str:
        completion = await self._with_retry(
            self._client.chat.completions.create,
            model=self._model,
            messages=messages,
            temperature=self._temperature,
            stream=False,
        )
        content = completion.choices[0].message.content
        if not content:
            raise RuntimeError("Groq returned an empty response")
        return content

    def stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        return self._stream(messages)

    async def _stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        response = await self._with_retry(
            self._client.chat.completions.create,
            model=self._model,
            messages=messages,
            temperature=self._temperature,
            stream=True,
        )
        async for chunk in response:
            if not chunk.choices:
                continue
            content = chunk.choices[0].delta.content
            if content:
                yield content

    async def _with_retry(
        self, func: Callable[..., Awaitable[T]], **kwargs: Any
    ) -> T:
        delay = self._retry_base_delay
        for attempt in range(1, self._max_retries + 1):
            try:
                return await func(**kwargs)
            except (RateLimitError, APIConnectionError) as exc:
                if attempt == self._max_retries:
                    raise
                logger.warning(
                    "Groq call failed (%s, attempt %d/%d), retrying in %.1fs",
                    type(exc).__name__,
                    attempt,
                    self._max_retries,
                    delay,
                )
            await asyncio.sleep(delay + random.uniform(0, delay * 0.25))
            delay *= 2
        raise RuntimeError("unreachable")
