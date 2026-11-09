import asyncio

from app.core.config import settings
from app.providers import get_embedding_provider


async def main() -> None:
    provider = get_embedding_provider()
    vector = await provider.embed_query("Qu'est-ce que DocMind ?")
    print(f"model={settings.embedding_model}")
    print(f"dimension={len(vector)} expected={settings.embedding_dim}")
    print(f"first_values={[round(value, 4) for value in vector[:5]]}")
    assert len(vector) == settings.embedding_dim, "Embedding dimension mismatch"


if __name__ == "__main__":
    asyncio.run(main())
