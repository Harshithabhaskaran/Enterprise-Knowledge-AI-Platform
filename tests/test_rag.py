
import uuid
from types import SimpleNamespace

import pytest

from backend.app.services import rag_service


class FakeResult:
    def __init__(self, documents):
        self.documents = documents

    def scalars(self):
        return self

    def all(self):
        return self.documents


class FakeDB:
    def __init__(self, documents):
        self.documents = documents

    def execute(self, statement):
        return FakeResult(self.documents)


def test_normalize_content_removes_whitespace_differences():
    first = "FastAPI   PostgreSQL"
    second = " fastapi\npostgresql "

    assert (
        rag_service.normalize_content(first)
        == rag_service.normalize_content(second)
    )


def test_duplicate_content_preserves_all_source_citations(
    monkeypatch,
):
    tenant_id = uuid.uuid4()
    document_id_1 = uuid.uuid4()
    document_id_2 = uuid.uuid4()

    documents = [
        SimpleNamespace(
            id=document_id_1,
            filename="document_one.txt",
        ),
        SimpleNamespace(
            id=document_id_2,
            filename="document_two.txt",
        ),
    ]

    duplicate_content = (
        "Our platform uses FastAPI and PostgreSQL."
    )

    search_results = [
        {
            "document_id": str(document_id_1),
            "chunk_id": str(uuid.uuid4()),
            "chunk_index": 0,
            "content": duplicate_content,
            "sources": ["semantic", "keyword"],
        },
        {
            "document_id": str(document_id_2),
            "chunk_id": str(uuid.uuid4()),
            "chunk_index": 0,
            "content": duplicate_content,
            "sources": ["semantic"],
        },
    ]

    captured_messages = {}

    def fake_hybrid_search(**kwargs):
        return search_results

    def fake_llm_response(**kwargs):
        captured_messages["messages"] = kwargs["messages"]
        return "The platform uses FastAPI and PostgreSQL. [Source 1]"

    monkeypatch.setattr(
        rag_service,
        "hybrid_search",
        fake_hybrid_search,
    )

    monkeypatch.setattr(
        rag_service,
        "generate_llm_response",
        fake_llm_response,
    )

    db = FakeDB(documents)

    result = rag_service.answer_question(
        db=db,
        query="Which technologies does the platform use?",
        tenant_id=tenant_id,
    )

    assert len(result["citations"]) == 2

    assert {
        citation["citation_id"]
        for citation in result["citations"]
    } == {1}

    assert {
        citation["filename"]
        for citation in result["citations"]
    } == {
        "document_one.txt",
        "document_two.txt",
    }

    user_prompt = captured_messages["messages"][1]["content"]

    assert user_prompt.count(duplicate_content) == 1
    assert "[Source 1]" in user_prompt


# --------------------------------------------------
# RAG Context Budget Tests
# --------------------------------------------------


def test_prepare_context_respects_character_budget():
    unique_context = {
        "first": {
            "content": "A" * 100,
            "sources": [
                {
                    "document_id": str(uuid.uuid4()),
                    "filename": "first.txt",
                    "chunk_id": str(uuid.uuid4()),
                    "chunk_index": 0,
                    "retrieval_sources": ["semantic"],
                }
            ],
        },
        "second": {
            "content": "B" * 100,
            "sources": [
                {
                    "document_id": str(uuid.uuid4()),
                    "filename": "second.txt",
                    "chunk_id": str(uuid.uuid4()),
                    "chunk_index": 1,
                    "retrieval_sources": ["keyword"],
                }
            ],
        },
    }

    context, citations = rag_service.prepare_context(
        unique_context=unique_context,
        max_chars=120,
    )

    content_blocks = context.split("<document_content>\n")[1:]

    included_contents = [
        block.split("\n</document_content>")[0]
        for block in content_blocks
    ]

    assert len(included_contents[0]) == 100
    assert len(included_contents[1]) == 20

    assert included_contents[0] == "A" * 100
    assert included_contents[1] == "B" * 20

    assert sum(len(content) for content in included_contents) == 120
    assert len(citations) == 2


def test_prepare_context_truncates_last_chunk():
    unique_context = {
        "first": {
            "content": "X" * 200,
            "sources": [
                {
                    "document_id": str(uuid.uuid4()),
                    "filename": "large.txt",
                    "chunk_id": str(uuid.uuid4()),
                    "chunk_index": 0,
                    "retrieval_sources": ["semantic"],
                }
            ],
        },
    }

    context, citations = rag_service.prepare_context(
        unique_context=unique_context,
        max_chars=50,
    )

    included_content = (
        context.split("<document_content>\n")[1]
        .split("\n</document_content>")[0]
    )

    assert len(included_content) == 50
    assert included_content == "X" * 50
    assert len(citations) == 1
    assert citations[0]["filename"] == "large.txt"


def test_prepare_context_returns_empty_for_empty_context():
    context, citations = rag_service.prepare_context(
        unique_context={},
        max_chars=100,
    )

    assert context == ""
    assert citations == []


def test_prepare_context_rejects_nonpositive_budget():
    with pytest.raises(ValueError):
        rag_service.prepare_context(
            unique_context={},
            max_chars=0,
        )


def test_prepare_context_preserves_multiple_sources_for_same_content():
    content = "Shared enterprise knowledge"

    unique_context = {
        "shared": {
            "content": content,
            "sources": [
                {
                    "document_id": str(uuid.uuid4()),
                    "filename": "source_a.txt",
                    "chunk_id": str(uuid.uuid4()),
                    "chunk_index": 0,
                    "retrieval_sources": ["semantic"],
                },
                {
                    "document_id": str(uuid.uuid4()),
                    "filename": "source_b.txt",
                    "chunk_id": str(uuid.uuid4()),
                    "chunk_index": 2,
                    "retrieval_sources": ["semantic", "keyword"],
                },
            ],
        },
    }

    context, citations = rag_service.prepare_context(
        unique_context=unique_context,
        max_chars=1000,
    )

    assert context.count(content) == 1
    assert len(citations) == 2
    assert citations[0]["citation_id"] == citations[1]["citation_id"]
    assert citations[0]["filename"] == "source_a.txt"
    assert citations[1]["filename"] == "source_b.txt"
