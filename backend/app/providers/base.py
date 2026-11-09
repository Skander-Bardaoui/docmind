from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import TypedDict


class ChatMessage(TypedDict):
    role: str
    content: str


class ProviderConfigurationError(RuntimeError):
    """Raised when a provider cannot be configured."""


class EmbeddingProvider(ABC):
    """Turns text into vectors suitable for cosine similarity search."""

    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed passages for indexing."""

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""


class LLMProvider(ABC):
    """Generates chat completions."""

    @abstractmethod
    async def generate(self, messages: list[ChatMessage]) -> str:
        """Return the full completion for the given messages."""

    @abstractmethod
    def stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        """Yield completion tokens as they are produced."""
