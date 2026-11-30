
import uuid

import pytest
from sqlalchemy import select

from backend.app.db.session import SessionLocal
from backend.app.models.document_chunk import DocumentChunk
from backend.app.services.keyword_search import (
    search_document_chunks_by_keyword,
)
from backend.app.services.vector_search import (
    search_document_chunks,
)
from backend.app.services.hybrid_search import hybrid_search
from backend.app.services.vector_service import (
    index_document_chunks,
)
from backend.app.services.vector_store import (
    close_qdrant_client,
)
from tests.test_api import client, create_test_tenant


@pytest.fixture
def search_data():
    tenant = create_test_tenant()
    tenant_id = uuid.UUID(tenant["id"])

    content = (
        b"Enterprise knowledge platform uses PostgreSQL "
        b"for relational database storage and Qdrant "
        b"for semantic vector search."
    )

    response = client.post(
        f"/api/v1/tenants/{tenant_id}/documents/",
        files={
            "file": (
                "search_test.txt",
                content,
                "text/plain",
            )
        },
    )

    assert response.status_code == 201

    document_id = uuid.UUID(response.json()["id"])

    with SessionLocal() as db:
        statement = (
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.tenant_id == tenant_id,
            )
            .order_by(DocumentChunk.chunk_index.asc())
        )

        chunks = list(
            db.execute(statement).scalars().all()
        )

        assert chunks

        index_document_chunks(chunks)

        chunk_ids = [str(chunk.id) for chunk in chunks]

    yield {
        "tenant_id": tenant_id,
        "document_id": document_id,
        "chunk_ids": chunk_ids,
    }

    # Remove the uploaded document and its stored file.
    client.delete(
        f"/api/v1/tenants/{tenant_id}/documents/{document_id}"
    )

    # Remove any remaining test vectors.
    from backend.app.services.vector_service import (
        delete_document_vectors,
    )

    delete_document_vectors(
        document_id=document_id,
        tenant_id=tenant_id,
    )

    close_qdrant_client()

    # Remove the test tenant.
    client.delete(f"/api/v1/tenants/{tenant_id}")


def test_keyword_search_returns_relevant_chunks(search_data):
    with SessionLocal() as db:
        results = search_document_chunks_by_keyword(
            db=db,
            query="PostgreSQL database storage",
            tenant_id=search_data["tenant_id"],
            limit=5,
        )

    assert results
    assert results[0]["chunk_id"] in search_data["chunk_ids"]


def test_keyword_search_enforces_tenant_isolation(search_data):
    with SessionLocal() as db:
        results = search_document_chunks_by_keyword(
            db=db,
            query="PostgreSQL database storage",
            tenant_id=uuid.uuid4(),
            limit=5,
        )

    assert results == []


def test_semantic_search_returns_relevant_chunks(search_data):
    results = search_document_chunks(
        query="Where is relational database information stored?",
        tenant_id=search_data["tenant_id"],
        limit=5,
    )

    assert results
    assert results[0]["chunk_id"] in search_data["chunk_ids"]


def test_semantic_search_enforces_tenant_isolation(search_data):
    results = search_document_chunks(
        query="PostgreSQL database storage",
        tenant_id=uuid.uuid4(),
        limit=5,
    )

    assert results == []


def test_hybrid_search_combines_both_sources(search_data):
    with SessionLocal() as db:
        results = hybrid_search(
            db=db,
            query="PostgreSQL database storage",
            tenant_id=search_data["tenant_id"],
            limit=5,
        )

    assert results

    matching_result = next(
        (
            result
            for result in results
            if result["chunk_id"] in search_data["chunk_ids"]
        ),
        None,
    )

    assert matching_result is not None
    assert "semantic" in matching_result["sources"]
    assert "keyword" in matching_result["sources"]


def test_keyword_search_rejects_empty_query():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            search_document_chunks_by_keyword(
                db=db,
                query=" ",
                tenant_id=uuid.uuid4(),
            )


def test_semantic_search_rejects_empty_query():
    with pytest.raises(ValueError):
        search_document_chunks(
            query=" ",
            tenant_id=uuid.uuid4(),
        )


def test_hybrid_search_rejects_empty_query():
    with SessionLocal() as db:
        with pytest.raises(ValueError):
            hybrid_search(
                db=db,
                query=" ",
                tenant_id=uuid.uuid4(),
            )


# --------------------------------------------------
# Isolated Hybrid Ranking Unit Tests
# --------------------------------------------------


def test_hybrid_search_preserves_source_scores_and_ranks(
    monkeypatch,
):
    tenant_id = uuid.uuid4()
    chunk_id = str(uuid.uuid4())

    semantic_results = [
        {
            "chunk_id": chunk_id,
            "document_id": str(uuid.uuid4()),
            "content": "Relevant enterprise knowledge",
            "score": 0.91,
        }
    ]

    keyword_results = [
        {
            "chunk_id": chunk_id,
            "document_id": str(uuid.uuid4()),
            "content": "Relevant enterprise knowledge",
            "score": 0.42,
        }
    ]

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks",
        lambda **kwargs: semantic_results,
    )

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks_by_keyword",
        lambda **kwargs: keyword_results,
    )

    results = hybrid_search(
        db=None,
        query="enterprise knowledge",
        tenant_id=tenant_id,
    )

    assert len(results) == 1

    result = results[0]

    assert result["semantic_score"] == 0.91
    assert result["keyword_score"] == 0.42
    assert result["semantic_rank"] == 1
    assert result["keyword_rank"] == 1
    assert result["sources"] == ["semantic", "keyword"]

    expected_rrf = (1 / 61) + (1 / 61)

    assert result["rrf_score"] == pytest.approx(
        expected_rrf
    )


def test_hybrid_search_ranks_combined_retrieval_higher(
    monkeypatch,
):
    tenant_id = uuid.uuid4()

    chunk_a = str(uuid.uuid4())
    chunk_b = str(uuid.uuid4())
    chunk_c = str(uuid.uuid4())

    semantic_results = [
        {
            "chunk_id": chunk_a,
            "content": "Chunk A",
            "score": 0.90,
        },
        {
            "chunk_id": chunk_b,
            "content": "Chunk B",
            "score": 0.80,
        },
    ]

    keyword_results = [
        {
            "chunk_id": chunk_b,
            "content": "Chunk B",
            "score": 0.50,
        },
        {
            "chunk_id": chunk_c,
            "content": "Chunk C",
            "score": 0.40,
        },
    ]

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks",
        lambda **kwargs: semantic_results,
    )

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks_by_keyword",
        lambda **kwargs: keyword_results,
    )

    results = hybrid_search(
        db=None,
        query="ranking test",
        tenant_id=tenant_id,
        limit=3,
    )

    assert [result["chunk_id"] for result in results] == [
        chunk_b,
        chunk_a,
        chunk_c,
    ]

    # Chunk B is ranked first because both retrievers found it.
    assert results[0]["sources"] == [
        "semantic",
        "keyword",
    ]

    assert results[0]["semantic_rank"] == 2
    assert results[0]["keyword_rank"] == 1

    # Chunk A is semantic-only.
    assert results[1]["sources"] == ["semantic"]

    # Chunk C is keyword-only.
    assert results[2]["sources"] == ["keyword"]


def test_hybrid_search_does_not_duplicate_sources(
    monkeypatch,
):
    tenant_id = uuid.uuid4()
    chunk_id = str(uuid.uuid4())

    repeated_semantic_results = [
        {
            "chunk_id": chunk_id,
            "content": "Repeated chunk",
            "score": 0.90,
        },
        {
            "chunk_id": chunk_id,
            "content": "Repeated chunk",
            "score": 0.85,
        },
    ]

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks",
        lambda **kwargs: repeated_semantic_results,
    )

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks_by_keyword",
        lambda **kwargs: [],
    )

    results = hybrid_search(
        db=None,
        query="repeated chunk",
        tenant_id=tenant_id,
    )

    assert len(results) == 1
    assert results[0]["sources"] == ["semantic"]
    assert results[0]["semantic_rank"] == 2


def test_hybrid_search_rejects_invalid_rrf_constant(
    monkeypatch,
):
    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks",
        lambda **kwargs: [],
    )

    monkeypatch.setattr(
        "backend.app.services.hybrid_search.search_document_chunks_by_keyword",
        lambda **kwargs: [],
    )

    with pytest.raises(ValueError):
        hybrid_search(
            db=None,
            query="valid query",
            tenant_id=uuid.uuid4(),
            rrf_k=0,
        )
