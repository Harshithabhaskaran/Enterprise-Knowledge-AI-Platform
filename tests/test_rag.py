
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
    def __init__(
        self,
        documents,
        chunks=None,
        scalar_result=None,
    ):
        self.documents = documents
        self.chunks = chunks or []
        self.scalar_result = scalar_result
        self.executed_statements = []

    def scalar(self, statement):
        if self.scalar_result is not None:
            return self.scalar_result

        return self.documents[0] if self.documents else None

    def execute(self, statement):
        self.executed_statements.append(statement)
        sql = str(statement).lower()

        if "document_chunks" in sql:
            chunks = list(self.chunks)

            if "chunk_index desc" in sql:
                chunks.sort(
                    key=lambda chunk: chunk.chunk_index,
                    reverse=True,
                )
            else:
                chunks.sort(
                    key=lambda chunk: chunk.chunk_index,
                )

            limit_clause = statement._limit_clause

            if limit_clause is not None:
                chunks = chunks[:limit_clause.value]

            return FakeResult(chunks)

        return FakeResult(self.documents)


def make_document(
    filename="document.txt",
    status="completed",
    document_id=None,
    tenant_id=None,
):
    return SimpleNamespace(
        id=document_id or uuid.uuid4(),
        tenant_id=tenant_id or uuid.uuid4(),
        filename=filename,
        status=status,
    )


def make_chunk(
    document_id,
    tenant_id,
    chunk_index,
    content=None,
):
    return SimpleNamespace(
        id=uuid.uuid4(),
        document_id=document_id,
        tenant_id=tenant_id,
        chunk_index=chunk_index,
        content=content or f"Content of chunk {chunk_index}",
    )


# --------------------------------------------------
# Content Normalization Tests
# --------------------------------------------------


def test_normalize_content_removes_whitespace_differences():
    first = "FastAPI   PostgreSQL"
    second = " fastapi\npostgresql "

    assert (
        rag_service.normalize_content(first)
        == rag_service.normalize_content(second)
    )


# --------------------------------------------------
# Duplicate Content and Citation Tests
# --------------------------------------------------


def test_duplicate_content_preserves_all_source_citations(
    monkeypatch,
):
    tenant_id = uuid.uuid4()
    document_id_1 = uuid.uuid4()
    document_id_2 = uuid.uuid4()

    documents = [
        make_document(
            filename="document_one.txt",
            document_id=document_id_1,
            tenant_id=tenant_id,
        ),
        make_document(
            filename="document_two.txt",
            document_id=document_id_2,
            tenant_id=tenant_id,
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


# --------------------------------------------------
# Position Query Detection Tests
# --------------------------------------------------


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("What is the first sentence?", ("first", 1)),
        ("Explain the first paragraph.", ("first", 2)),
        ("Summarize the first section.", ("first", 2)),
        ("What is mentioned at the beginning?", ("first", 1)),
        ("Explain the opening section.", ("first", 1)),
        ("What is at the start of the document?", ("first", 1)),
        ("What is the last sentence?", ("last", 1)),
        ("Summarize the last paragraph.", ("last", 2)),
        ("Explain the final section.", ("last", 2)),
        ("What is discussed in the conclusion?", ("last", 1)),
        ("Explain the ending of the document.", ("last", 1)),
        ("What is the most important concept?", (None, 0)),
    ],
)
def test_detect_position_query(query, expected):
    assert rag_service.detect_position_query(query) == expected


# --------------------------------------------------
# Position-Based Chunk Retrieval Tests
# --------------------------------------------------


def test_get_position_chunks_retrieves_first_chunks():
    tenant_id = uuid.uuid4()
    document_id = uuid.uuid4()

    chunks = [
        make_chunk(document_id, tenant_id, index)
        for index in range(4)
    ]

    db = FakeDB(documents=[], chunks=chunks)

    result = rag_service.get_position_chunks(
        db=db,
        tenant_id=tenant_id,
        document_id=document_id,
        position="first",
        limit=2,
    )

    assert [item["chunk_index"] for item in result] == [0, 1]
    assert all(item["sources"] == ["position"] for item in result)

    statement = db.executed_statements[0]
    params = statement.compile().params

    assert tenant_id in params.values()
    assert document_id in params.values()
    assert "chunk_index asc" in str(statement).lower()


def test_get_position_chunks_retrieves_last_chunks_in_natural_order():
    tenant_id = uuid.uuid4()
    document_id = uuid.uuid4()

    chunks = [
        make_chunk(document_id, tenant_id, index)
        for index in range(5)
    ]

    db = FakeDB(documents=[], chunks=chunks)

    result = rag_service.get_position_chunks(
        db=db,
        tenant_id=tenant_id,
        document_id=document_id,
        position="last",
        limit=2,
    )

    assert [item["chunk_index"] for item in result] == [3, 4]

    statement = db.executed_statements[0]

    assert "chunk_index desc" in str(statement).lower()


def test_get_position_chunks_returns_empty_when_no_chunks_exist():
    db = FakeDB(documents=[], chunks=[])

    result = rag_service.get_position_chunks(
        db=db,
        tenant_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        position="first",
        limit=2,
    )

    assert result == []


# --------------------------------------------------
# Document-Scoped Retrieval Tests
# --------------------------------------------------


def test_answer_question_passes_document_id_to_hybrid_search(
    monkeypatch,
):
    tenant_id = uuid.uuid4()
    document = make_document(tenant_id=tenant_id)

    captured = {}

    def fake_hybrid_search(**kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr(
        rag_service,
        "hybrid_search",
        fake_hybrid_search,
    )

    db = FakeDB(
        documents=[document],
        scalar_result=document,
    )

    result = rag_service.answer_question(
        db=db,
        query="Explain the architecture.",
        tenant_id=tenant_id,
        document_id=document.id,
    )

    assert captured["tenant_id"] == tenant_id
    assert captured["document_id"] == document.id
    assert result["citations"] == []
    assert "could not find relevant information" in result["answer"].lower()


def test_answer_question_rejects_document_from_another_tenant(
    monkeypatch,
):
    tenant_id = uuid.uuid4()

    db = FakeDB(
        documents=[],
        scalar_result=None,
    )

    def unexpected_search(**kwargs):
        pytest.fail("Search must not run for an invalid document.")

    monkeypatch.setattr(
        rag_service,
        "hybrid_search",
        unexpected_search,
    )

    with pytest.raises(
        ValueError,
        match="Selected document was not found",
    ):
        rag_service.answer_question(
            db=db,
            query="Explain this document.",
            tenant_id=tenant_id,
            document_id=uuid.uuid4(),
        )


def test_answer_question_rejects_document_that_is_not_completed(
    monkeypatch,
):
    tenant_id = uuid.uuid4()

    document = make_document(
        status="processing",
        tenant_id=tenant_id,
    )

    db = FakeDB(
        documents=[document],
        scalar_result=document,
    )

    def unexpected_search(**kwargs):
        pytest.fail("Search must not run for an unready document.")

    monkeypatch.setattr(
        rag_service,
        "hybrid_search",
        unexpected_search,
    )

    with pytest.raises(
        ValueError,
        match="Selected document is not ready for chat",
    ):
        rag_service.answer_question(
            db=db,
            query="Explain this document.",
            tenant_id=tenant_id,
            document_id=document.id,
        )


# --------------------------------------------------
# Position-Aware Answer Tests
# --------------------------------------------------


def test_position_query_asks_user_to_select_when_multiple_documents_exist():
    tenant_id = uuid.uuid4()

    documents = [
        make_document(
            filename="first.txt",
            tenant_id=tenant_id,
        ),
        make_document(
            filename="second.txt",
            tenant_id=tenant_id,
        ),
    ]

    db = FakeDB(documents=documents)

    result = rag_service.answer_question(
        db=db,
        query="What is the first sentence?",
        tenant_id=tenant_id,
    )

    assert result["citations"] == []
    assert "multiple documents" in result["answer"].lower()
    assert "first.txt" in result["answer"]
    assert "second.txt" in result["answer"]


def test_position_query_returns_message_when_no_completed_documents_exist():
    db = FakeDB(documents=[])

    result = rag_service.answer_question(
        db=db,
        query="What is the first sentence?",
        tenant_id=uuid.uuid4(),
    )

    assert result["citations"] == []
    assert "no completed documents" in result["answer"].lower()


def test_position_query_uses_selected_document_and_returns_position_citation(
    monkeypatch,
):
    tenant_id = uuid.uuid4()
    document = make_document(
        filename="selected.txt",
        tenant_id=tenant_id,
    )

    chunks = [
        make_chunk(
            document_id=document.id,
            tenant_id=tenant_id,
            chunk_index=index,
            content=f"Selected document chunk {index}",
        )
        for index in range(3)
    ]

    db = FakeDB(
        documents=[document],
        chunks=chunks,
        scalar_result=document,
    )

    captured = {}

    def fake_llm_response(**kwargs):
        captured["messages"] = kwargs["messages"]
        return "The first content is in the selected document. [Source 1]"

    monkeypatch.setattr(
        rag_service,
        "generate_llm_response",
        fake_llm_response,
    )

    result = rag_service.answer_question(
        db=db,
        query="What is the first sentence?",
        tenant_id=tenant_id,
        document_id=document.id,
    )

    assert len(result["citations"]) == 1
    assert result["citations"][0]["filename"] == "selected.txt"
    assert result["citations"][0]["chunk_index"] == 0
    assert result["citations"][0]["retrieval_sources"] == ["position"]

    user_prompt = captured["messages"][1]["content"]

    assert "Selected document chunk 0" in user_prompt
    assert "Selected document chunk 2" not in user_prompt


# --------------------------------------------------
# Input Validation Tests
# --------------------------------------------------


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        None,
    ],
)
def test_answer_question_rejects_empty_queries(query):
    with pytest.raises(ValueError, match="Question must not be empty"):
        rag_service.answer_question(
            db=FakeDB(documents=[]),
            query=query,
            tenant_id=uuid.uuid4(),
        )


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_answer_question_rejects_invalid_limits(limit):
    with pytest.raises(
        ValueError,
        match="Limit must be between 1 and 100",
    ):
        rag_service.answer_question(
            db=FakeDB(documents=[]),
            query="Explain the architecture.",
            tenant_id=uuid.uuid4(),
            limit=limit,
        )
