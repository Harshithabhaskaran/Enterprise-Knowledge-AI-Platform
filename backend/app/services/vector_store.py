
from functools import lru_cache

from qdrant_client import QdrantClient, models

from backend.app.core.config import settings


@lru_cache(maxsize=1)
def get_qdrant_client() -> QdrantClient:
    """
    Create and cache a persistent local Qdrant client.
    """
    settings.qdrant_storage_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return QdrantClient(
        path=str(settings.qdrant_storage_path)
    )


def create_collection() -> None:
    """
    Create the document-chunk vector collection if it
    does not already exist.
    """
    client = get_qdrant_client()

    collection_name = settings.qdrant_collection_name

    if client.collection_exists(collection_name):
        return

    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(
            size=settings.embedding_dimension,
            distance=models.Distance.COSINE,
        ),
    )


def collection_exists() -> bool:
    """
    Check whether the configured vector collection exists.
    """
    client = get_qdrant_client()

    return client.collection_exists(
        settings.qdrant_collection_name
    )


def close_qdrant_client() -> None:
    """
    Close the cached Qdrant client and clear its cache.
    """
    cached_client = get_qdrant_client.cache_info().currsize

    if not cached_client:
        return

    client = get_qdrant_client()

    try:
        client.close()
    finally:
        get_qdrant_client.cache_clear()
