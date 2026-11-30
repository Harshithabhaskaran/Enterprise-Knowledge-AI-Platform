
from uuid import UUID

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk
from backend.app.services.text_chunker import TextChunk


def save_document_chunks(
    db: Session,
    document_id: UUID,
    tenant_id: UUID,
    chunks: list[TextChunk],
) -> list[DocumentChunk]:
    """Save processed text chunks for a document."""

    if not chunks:
        return []

    chunk_records = [
        DocumentChunk(
            document_id=document_id,
            tenant_id=tenant_id,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            start_char=chunk.start_char,
            end_char=chunk.end_char,
        )
        for chunk in chunks
    ]

    db.add_all(chunk_records)
    db.flush()

    return chunk_records


def get_chunks_by_document(
    db: Session,
    document_id: UUID,
    tenant_id: UUID,
) -> list[DocumentChunk]:
    """Retrieve all chunks belonging to a document."""

    statement = (
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.tenant_id == tenant_id,
        )
        .order_by(DocumentChunk.chunk_index.asc())
    )

    return list(db.execute(statement).scalars().all())


def get_chunks_by_tenant(
    db: Session,
    tenant_id: UUID,
) -> list[DocumentChunk]:
    """Retrieve all chunks belonging to a tenant."""

    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.tenant_id == tenant_id)
        .order_by(
            DocumentChunk.document_id.asc(),
            DocumentChunk.chunk_index.asc(),
        )
    )

    return list(db.execute(statement).scalars().all())


def delete_document_chunks(
    db: Session,
    document_id: UUID,
    tenant_id: UUID,
) -> int:
    """Delete all chunks belonging to a document."""

    statement = (
        delete(DocumentChunk)
        .where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.tenant_id == tenant_id,
        )
    )

    result = db.execute(statement)

    return result.rowcount or 0
