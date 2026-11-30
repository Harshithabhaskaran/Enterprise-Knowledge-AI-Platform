
import re
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk


def search_document_chunks_by_keyword(
    db: Session,
    query: str,
    tenant_id: UUID,
    limit: int = 5,
) -> list[dict]:
    """
    Search document chunks using PostgreSQL full-text search.

    Uses OR matching to improve recall for natural-language queries.
    Results are restricted to the requested tenant.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query must not be empty.")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100.")

    terms = re.findall(r"[A-Za-z0-9_]+", query.lower())

    if not terms:
        return []

    or_query = " | ".join(terms)

    search_query = func.to_tsquery(
        "english",
        or_query,
    )

    rank = func.ts_rank(
        DocumentChunk.search_vector,
        search_query,
    )

    statement = (
        select(
            DocumentChunk,
            rank.label("score"),
        )
        .where(
            DocumentChunk.tenant_id == tenant_id,
            DocumentChunk.search_vector.op("@@")(
                search_query
            ),
        )
        .order_by(rank.desc())
        .limit(limit)
    )

    rows = db.execute(statement).all()

    return [
        {
            "chunk_id": str(chunk.id),
            "document_id": str(chunk.document_id),
            "tenant_id": str(chunk.tenant_id),
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "score": float(score),
        }
        for chunk, score in rows
    ]
