from app.providers.factory import get_embedding_provider
from app.providers.local_embeddings import LocalEmbeddings


def test_embedding_factory_returns_cached_local_provider():
    provider = get_embedding_provider()

    assert isinstance(provider, LocalEmbeddings)
    assert get_embedding_provider() is provider
