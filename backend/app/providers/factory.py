from functools import lru_cache

from app.core.config import settings
from app.providers.base import EmbeddingProvider, LLMProvider, ProviderConfigurationError
from app.providers.groq_llm import GroqLLM
from app.providers.local_embeddings import LocalEmbeddings


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    """Return the configured embedding provider (single cached instance)."""
    if settings.embedding_provider == "local":
        return LocalEmbeddings(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dim,
            batch_size=settings.embedding_batch_size,
        )
    raise ProviderConfigurationError(
        f"Unsupported EMBEDDING_PROVIDER: {settings.embedding_provider}"
    )


@lru_cache
def get_llm_provider() -> LLMProvider:
    """Return the configured LLM provider (single cached instance)."""
    if settings.llm_provider == "groq":
        return GroqLLM(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            timeout=settings.groq_timeout_seconds,
            max_retries=settings.groq_max_retries,
        )
    raise ProviderConfigurationError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")
