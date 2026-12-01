
from uuid import UUID

from qdrant_client import models

from backend.app.core.config import settings
from backend.app.services.embedding_service import generate_embedding
from backend.app.services.vector_store import get_qdrant_client


def search_document_chunks(
    query: str,
    tenant_id: UUID,
    limit: int = 5,
    document_id: UUID | None = None,
) -> list[dict]:
    """
    Search document chunks using semantic similarity.

    Results are always tenant-scoped and can optionally
    be restricted to a specific document.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query must not be empty.")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100.")

    client = get_qdrant_client()
    collection_name = settings.qdrant_collection_name

    if not client.collection_exists(collection_name):
        return []

    query_vector = generate_embedding(query)

    filter_conditions = [
        models.FieldCondition(
            key="tenant_id",
            match=models.MatchValue(value=str(tenant_id)),
        )
    ]

    if document_id is not None:
        filter_conditions.append(
            models.FieldCondition(
                key="document_id",
                match=models.MatchValue(value=str(document_id)),
            )
        )

    query_filter = models.Filter(
        must=filter_conditions,
    )

    response = client.query_points(
        collection_name=collection_name,
        query=query_vector,
        query_filter=query_filter,
        limit=limit,
        score_threshold=settings.semantic_similarity_threshold,
        with_payload=True,
    )

    results = []

    for point in response.points:
        payload = point.payload or {}

        results.append(
            {
                "chunk_id": payload.get("chunk_id"),
                "document_id": payload.get("document_id"),
                "tenant_id": payload.get("tenant_id"),
                "chunk_index": payload.get("chunk_index"),
                "content": payload.get("content"),
                "score": point.score,
            }
        )

    return results
