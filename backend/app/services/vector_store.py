
from functools import lru_cache

from qdrant_client import QdrantClient, models

from backend.app.core.config import settings


@lru_cache(maxsize=1)
def get_qdrant_client() -> QdrantClient:
    """
    Create and cache either a local or cloud Qdrant client.
    """

    if settings.qdrant_url:
        if not settings.qdrant_api_key:
            raise RuntimeError(
                "QDRANT_API_KEY is required when QDRANT_URL is configured."
            )

        return QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key.get_secret_value(),
        )

    settings.qdrant_storage_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return QdrantClient(
        path=str(settings.qdrant_storage_path)
    )


def create_collection() -> None:
    """
    Create the vector collection if missing and ensure
    all required keyword payload indexes exist.
    """

    client = get_qdrant_client()
    collection_name = settings.qdrant_collection_name

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=settings.embedding_dimension,
                distance=models.Distance.COSINE,
            ),
        )

    collection_info = client.get_collection(collection_name)

    required_indexes = {
        "tenant_id": models.PayloadSchemaType.KEYWORD,
        "document_id": models.PayloadSchemaType.KEYWORD,
    }

    for field_name, field_schema in required_indexes.items():
        if field_name not in collection_info.payload_schema:
            client.create_payload_index(
                collection_name=collection_name,
                field_name=field_name,
                field_schema=field_schema,
                wait=True,
            )


def collection_exists() -> bool:
    """Check whether the configured vector collection exists."""

    return get_qdrant_client().collection_exists(
        settings.qdrant_collection_name
    )


def close_qdrant_client() -> None:
    """Close the cached Qdrant client and clear its cache."""

    if not get_qdrant_client.cache_info().currsize:
        return

    client = get_qdrant_client()

    try:
        client.close()
    finally:
        get_qdrant_client.cache_clear()
