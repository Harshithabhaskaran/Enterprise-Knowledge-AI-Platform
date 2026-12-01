
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.services.keyword_search import (
    search_document_chunks_by_keyword,
)
from backend.app.services.vector_search import (
    search_document_chunks,
)


def hybrid_search(
    db: Session,
    query: str,
    tenant_id: UUID,
    limit: int = 5,
    candidate_limit: int = 20,
    rrf_k: int = 60,
    document_id: UUID | None = None,
) -> list[dict]:
    """
    Combine semantic and keyword retrieval using
    Reciprocal Rank Fusion (RRF).

    Supports optional document-level filtering while
    preserving retrieval scores, ranks and sources.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query must not be empty.")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100.")

    if candidate_limit < 1 or candidate_limit > 100:
        raise ValueError(
            "Candidate limit must be between 1 and 100."
        )

    if rrf_k < 1:
        raise ValueError("RRF constant must be positive.")

    semantic_results = search_document_chunks(
        query=query.strip(),
        tenant_id=tenant_id,
        limit=candidate_limit,
        document_id=document_id,
    )

    keyword_results = search_document_chunks_by_keyword(
        db=db,
        query=query.strip(),
        tenant_id=tenant_id,
        limit=candidate_limit,
        document_id=document_id,
    )

    combined = {}

    retrieval_sources = {
        "semantic": semantic_results,
        "keyword": keyword_results,
    }

    for source_name, results in retrieval_sources.items():
        for rank, result in enumerate(results, start=1):
            chunk_id = result["chunk_id"]

            if chunk_id not in combined:
                combined[chunk_id] = {
                    **result,
                    "score": result.get("score"),
                    "semantic_score": None,
                    "keyword_score": None,
                    "semantic_rank": None,
                    "keyword_rank": None,
                    "rrf_score": 0.0,
                    "sources": [],
                }

            entry = combined[chunk_id]
            score = result.get("score")

            if source_name == "semantic":
                entry["semantic_score"] = score
                entry["semantic_rank"] = rank

            elif source_name == "keyword":
                entry["keyword_score"] = score
                entry["keyword_rank"] = rank

            if source_name not in entry["sources"]:
                entry["sources"].append(source_name)

            entry["rrf_score"] += 1.0 / (rrf_k + rank)

    ranked_results = sorted(
        combined.values(),
        key=lambda item: (
            item["rrf_score"],
            len(item["sources"]),
            -min(
                item["semantic_rank"] or float("inf"),
                item["keyword_rank"] or float("inf"),
            ),
        ),
        reverse=True,
    )

    return ranked_results[:limit]
