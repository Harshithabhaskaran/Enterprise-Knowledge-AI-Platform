
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.tenant import Tenant
from backend.app.models.user import User


class DocumentTenantNotFoundError(Exception):
    """Raised when the requested tenant does not exist."""


class DocumentUploaderNotFoundError(Exception):
    """Raised when the uploader does not belong to the tenant."""


def create_document(
    db: Session,
    tenant_id: UUID,
    uploaded_by_id: UUID | None,
    filename: str,
    storage_key: str,
    content_type: str,
    file_size: int,
) -> Document:
    """Create document metadata without committing the transaction."""

    tenant = db.get(Tenant, tenant_id)

    if tenant is None:
        raise DocumentTenantNotFoundError("Tenant not found.")

    if uploaded_by_id is not None:
        uploader = db.execute(
            select(User).where(
                User.id == uploaded_by_id,
                User.tenant_id == tenant_id,
            )
        ).scalar_one_or_none()

        if uploader is None:
            raise DocumentUploaderNotFoundError(
                "Uploader does not exist in this tenant."
            )

    document = Document(
        tenant_id=tenant_id,
        uploaded_by_id=uploaded_by_id,
        filename=filename,
        storage_key=storage_key,
        content_type=content_type,
        file_size=file_size,
        status="pending",
    )

    db.add(document)
    db.flush()

    return document


def update_document_status(
    db: Session,
    document: Document,
    status: str,
) -> Document:
    """Update the processing status of a document."""

    document.status = status
    db.flush()

    return document


def get_documents_by_tenant(
    db: Session,
    tenant_id: UUID,
) -> list[Document]:
    statement = (
        select(Document)
        .where(Document.tenant_id == tenant_id)
        .order_by(Document.created_at.desc())
    )

    return list(db.execute(statement).scalars().all())


def get_document_by_id(
    db: Session,
    tenant_id: UUID,
    document_id: UUID,
) -> Document | None:
    statement = select(Document).where(
        Document.id == document_id,
        Document.tenant_id == tenant_id,
    )

    return db.execute(statement).scalar_one_or_none()


def delete_document(
    db: Session,
    tenant_id: UUID,
    document_id: UUID,
) -> Document | None:
    document = get_document_by_id(db, tenant_id, document_id)

    if document is None:
        return None

    db.delete(document)
    db.commit()

    return document
