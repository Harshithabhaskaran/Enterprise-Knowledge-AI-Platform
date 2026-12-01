
import re
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk


QUERY_SYNONYMS = {
    "internship": ["intern"],
    "intern": ["internship"],
    "organisation": ["organization"],
    "organisations": ["organizations"],
    "cv": ["resume"],
    "resume": ["cv"],
    "cgpas": ["cgpa"],
    "qualifications": ["qualification"],
    "degrees": ["degree"],
}


QUERY_STOPWORDS = {
    "a", "an", "and", "are", "as", "about", "can", "could",
    "describe", "details", "do", "does", "document", "documents",
    "explain", "file", "files", "find", "for", "give", "has",
    "have", "how", "i", "in", "is", "it", "list", "mainly",
    "me", "mentioned", "of", "on", "or", "please", "provide",
    "show", "summarise", "summarize", "summary", "tell", "that",
    "the", "their", "this", "to", "uploaded", "was", "what",
    "which", "with", "would", "you", "your", "resume", "cv",
}


def search_document_chunks_by_keyword(
    db: Session,
    query: str,
    tenant_id: UUID,
    limit: int = 5,
    document_id: UUID | None = None,
) -> list[dict]:
    """
    Search document chunks using PostgreSQL full-text search.

    Meaningful query terms use OR logic so that relevant
    information spread across multiple chunks can be found.

    Results are tenant-scoped and optionally document-scoped.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query must not be empty.")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100.")

    terms = re.findall(r"[A-Za-z0-9_]+", query.lower())

    meaningful_terms = [
        term
        for term in terms
        if term not in QUERY_STOPWORDS
    ]

    if not meaningful_terms:
        return []

    expanded_terms = []
    seen_terms = set()

    for term in meaningful_terms:
        candidates = [term, *QUERY_SYNONYMS.get(term, [])]

        for candidate in candidates:
            if candidate not in seen_terms:
                seen_terms.add(candidate)
                expanded_terms.append(candidate)

    tsquery_string = " | ".join(
        f"({term})" for term in expanded_terms
    )

    search_query = func.to_tsquery(
        "english",
        tsquery_string,
    )

    rank = func.ts_rank(
        DocumentChunk.search_vector,
        search_query,
    )

    conditions = [
        DocumentChunk.tenant_id == tenant_id,
        DocumentChunk.search_vector.op("@@")(search_query),
    ]

    if document_id is not None:
        conditions.append(
            DocumentChunk.document_id == document_id
        )

    statement = (
        select(
            DocumentChunk,
            rank.label("score"),
        )
        .where(*conditions)
        .order_by(
            rank.desc(),
            DocumentChunk.chunk_index.asc(),
        )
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
