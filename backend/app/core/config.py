from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    database_url: str

    embedding_provider: Literal["local"] = "local"
    embedding_model: str = "intfloat/multilingual-e5-base"
    embedding_dim: int = Field(default=768, gt=0)
    embedding_batch_size: int = Field(default=32, gt=0)

    llm_provider: Literal["groq"] = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = Field(default=30.0, gt=0)
    groq_max_retries: int = Field(default=4, ge=1)

    chunk_size: int = Field(default=800, gt=0)
    chunk_overlap: int = Field(default=120, ge=0)
    similarity_threshold: float = Field(default=0.7, ge=0.0, le=1.0)

    hybrid_search_enabled: bool = True
    hybrid_candidate_limit: int = Field(default=20, ge=1)
    rrf_k: int = Field(default=60, ge=1)
    rerank_enabled: bool = True
    rerank_model: str = "BAAI/bge-reranker-v2-m3"
    rerank_candidates: int = Field(default=20, ge=1)
    rerank_batch_size: int = Field(default=16, gt=0)

    jwt_secret: str
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=1440, gt=0)
    auth_rate_limit_per_minute: int = Field(default=20, gt=0)
    chat_rate_limit_per_minute: int = Field(default=30, gt=0)
    upload_dir: Path = Path("./uploads")
    max_upload_mb: int = Field(default=20, gt=0)

    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        """Return CORS_ORIGINS as a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def check_chunk_overlap(self) -> "Settings":
        """Overlap must remain smaller than the chunk size."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()


settings = get_settings()
