import asyncio
from types import SimpleNamespace

import httpx
import pytest
from groq import RateLimitError

from app.providers.base import ChatMessage, ProviderConfigurationError
from app.providers.groq_llm import GroqLLM

MESSAGES: list[ChatMessage] = [{"role": "user", "content": "salut"}]


def make_rate_limit_error() -> RateLimitError:
    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return RateLimitError(
        "rate limited", response=httpx.Response(429, request=request), body=None
    )


class FakeCompletions:
    def __init__(
        self, content: str = "bonjour", failures: int = 0, stream_tokens: list[str] | None = None
    ) -> None:
        self.content = content
        self.failures = failures
        self.stream_tokens = stream_tokens or []
        self.calls = 0
        self.last_kwargs: dict = {}

    async def create(self, **kwargs):
        self.calls += 1
        self.last_kwargs = kwargs
        if self.calls <= self.failures:
            raise make_rate_limit_error()
        if kwargs.get("stream"):
            async def generate():
                for token in self.stream_tokens:
                    yield SimpleNamespace(
                        choices=[SimpleNamespace(delta=SimpleNamespace(content=token))]
                    )

            return generate()
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))]
        )


class FakeClient:
    def __init__(self, completions: FakeCompletions) -> None:
        self.chat = SimpleNamespace(completions=completions)


def make_provider(completions: FakeCompletions, **kwargs) -> GroqLLM:
    provider = GroqLLM(api_key="test-key", model="test-model", **kwargs)
    provider._client = FakeClient(completions)
    return provider


def collect_tokens(provider: GroqLLM, messages: list[ChatMessage]) -> list[str]:
    async def collect() -> list[str]:
        return [token async for token in provider.stream(messages)]

    return asyncio.run(collect())


def test_missing_api_key_raises_clear_error():
    with pytest.raises(ProviderConfigurationError, match="GROQ_API_KEY"):
        GroqLLM(api_key="", model="test-model")


def test_generate_returns_completion_content():
    completions = FakeCompletions(content="bonjour")
    provider = make_provider(completions)

    result = asyncio.run(provider.generate(MESSAGES))

    assert result == "bonjour"
    assert completions.last_kwargs["model"] == "test-model"
    assert completions.last_kwargs["temperature"] == 0.15
    assert completions.last_kwargs["stream"] is False


def test_stream_yields_tokens():
    completions = FakeCompletions(stream_tokens=["Bon", "jour", " !"])
    provider = make_provider(completions)

    assert collect_tokens(provider, MESSAGES) == ["Bon", "jour", " !"]
    assert completions.last_kwargs["stream"] is True


def test_retries_on_rate_limit_then_succeeds():
    completions = FakeCompletions(content="ok", failures=2)
    provider = make_provider(completions, max_retries=3, retry_base_delay=0.0)

    result = asyncio.run(provider.generate(MESSAGES))

    assert result == "ok"
    assert completions.calls == 3


def test_retry_exhaustion_raises_last_error():
    completions = FakeCompletions(failures=10)
    provider = make_provider(completions, max_retries=2, retry_base_delay=0.0)

    with pytest.raises(RateLimitError):
        asyncio.run(provider.generate(MESSAGES))

    assert completions.calls == 2
