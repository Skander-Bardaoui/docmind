import asyncio

from app.providers import ChatMessage, get_llm_provider


async def main() -> None:
    provider = get_llm_provider()
    messages: list[ChatMessage] = [
        {
            "role": "user",
            "content": "Explique en une phrase ce qu'est un système RAG.",
        }
    ]
    async for token in provider.stream(messages):
        print(token, end="", flush=True)
    print()


if __name__ == "__main__":
    asyncio.run(main())
