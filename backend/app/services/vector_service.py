from uuid import UUID, uuid5, NAMESPACE_URL

from qdrant_client import models

from backend.app.core.config import settings
from backend.app.models.document_chunk import DocumentChunk
from backend.app.services.embedding_service import generate_embeddings
from backend.app.services.vector_store import (
    get_qdrant_client,
    create_collection,
)


BATCH_SIZE = 8


def index_document_chunks(
    chunks: list[DocumentChunk],
) -> int:
    """
    Generate embeddings and index document chunks in small batches.

    Each vector stores its PostgreSQL chunk ID, document ID,
    tenant ID, chunk index and original text as metadata.
    """

    if not chunks:
        return 0

    create_collection()
    client = get_qdrant_client()

    indexed_count = 0

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]
        texts = [chunk.content for chunk in batch]

        embeddings = generate_embeddings(texts)

        points = []

        for chunk, embedding in zip(batch, embeddings):
            point_id = str(
                uuid5(NAMESPACE_URL, str(chunk.id))
            )

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload={
                        "chunk_id": str(chunk.id),
                        "document_id": str(chunk.document_id),
                        "tenant_id": str(chunk.tenant_id),
                        "chunk_index": chunk.chunk_index,
                        "content": chunk.content,
                        "start_char": chunk.start_char,
                        "end_char": chunk.end_char,
                    },
                )
            )

        client.upsert(
            collection_name=settings.qdrant_collection_name,
            points=points,
            wait=True,
        )

        indexed_count += len(points)

    return indexed_count


def delete_document_vectors(
    document_id: UUID,
    tenant_id: UUID,
) -> None:
    """
    Delete all vectors belonging to a specific document
    and tenant.
    """

    client = get_qdrant_client()

    if not client.collection_exists(
        settings.qdrant_collection_name
    ):
        return

    client.delete(
        collection_name=settings.qdrant_collection_name,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(
                            value=str(document_id)
                        ),
                    ),
                    models.FieldCondition(
                        key="tenant_id",
                        match=models.MatchValue(
                            value=str(tenant_id)
                        ),
                    ),
                ]
            )
        ),
        wait=True,
    )
