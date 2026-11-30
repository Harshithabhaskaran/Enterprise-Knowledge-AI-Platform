
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.document_chunk import DocumentChunk
from backend.app.schemas.document import DocumentResponse
from backend.app.services.chunk_service import save_document_chunks
from backend.app.services.document_pipeline import process_document
from backend.app.services.document_processor import DocumentProcessingError
from backend.app.services.document_service import (
    DocumentTenantNotFoundError,
    DocumentUploaderNotFoundError,
    create_document,
    delete_document,
    get_document_by_id,
    get_documents_by_tenant,
    update_document_status,
)
from backend.app.services.document_storage import (
    DocumentStorageError,
    delete_stored_file,
    save_uploaded_file,
)
from backend.app.services.vector_service import (
    index_document_chunks,
    delete_document_vectors,
)

router = APIRouter(
    prefix="/tenants/{tenant_id}/documents",
    tags=["Documents"],
)

ALLOWED_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument."
        "wordprocessingml.document"
    ),
    ".txt": "text/plain",
}


def validate_file_content(extension: str, storage_key: str) -> bool:
    """Validate the actual contents of an uploaded document."""

    file_path = Path(storage_key)

    if extension == ".pdf":
        with file_path.open("rb") as file:
            return file.read(5) == b"%PDF-"

    if extension == ".docx":
        try:
            with ZipFile(file_path) as archive:
                names = set(archive.namelist())
                return (
                    "[Content_Types].xml" in names
                    and "word/document.xml" in names
                )
        except (BadZipFile, OSError):
            return False

    if extension == ".txt":
        try:
            with file_path.open("rb") as file:
                while chunk := file.read(1024 * 1024):
                    if b"\x00" in chunk:
                        return False
                    chunk.decode("utf-8")

            return file_path.stat().st_size > 0

        except (UnicodeDecodeError, OSError):
            return False

    return False


@router.post(
    "/",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document_endpoint(
    tenant_id: UUID,
    file: UploadFile = File(...),
    uploaded_by_id: UUID | None = Form(default=None),
    db: Session = Depends(get_db),
):
    original_filename = Path(file.filename or "").name
    extension = Path(original_filename).suffix.lower()

    if not original_filename or extension not in ALLOWED_CONTENT_TYPES:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Allowed formats: PDF, DOCX, TXT.",
        )

    if file.content_type != ALLOWED_CONTENT_TYPES[extension]:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content type does not match its extension.",
        )

    storage_key = None
    document_committed = False
    document = None

    try:
        storage_key, file_size = await save_uploaded_file(file)

        if not validate_file_content(extension, storage_key):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file content is invalid.",
            )

        # Step 1: Create document metadata.
        document = create_document(
            db=db,
            tenant_id=tenant_id,
            uploaded_by_id=uploaded_by_id,
            filename=original_filename,
            storage_key=storage_key,
            content_type=ALLOWED_CONTENT_TYPES[extension],
            file_size=file_size,
        )

        # Step 2: Extract, clean and split the document.
        processing_result = process_document(storage_key)

        if not processing_result.chunks:
            raise DocumentProcessingError(
                "The document did not produce any searchable chunks."
            )

        # Step 3: Save chunks in PostgreSQL.
        save_document_chunks(
            db=db,
            document_id=document.id,
            tenant_id=tenant_id,
            chunks=processing_result.chunks,
        )

        # Step 4: Commit document metadata and chunks.
        db.commit()
        document_committed = True
        db.refresh(document)

        # Step 5: Load persisted chunks for vector indexing.
        chunks = (
            db.query(DocumentChunk)
            .filter(
                DocumentChunk.document_id == document.id,
                DocumentChunk.tenant_id == tenant_id,
            )
            .order_by(DocumentChunk.chunk_index)
            .all()
        )

        # Step 6: Generate embeddings and index in Qdrant.
        indexed_count = index_document_chunks(chunks)

        if indexed_count != len(chunks):
            raise RuntimeError(
                f"Expected to index {len(chunks)} chunks, "
                f"but indexed {indexed_count}."
            )

        # Step 7: Mark completed only after successful indexing.
        update_document_status(
            db=db,
            document=document,
            status="completed",
        )
        db.commit()
        db.refresh(document)

        return document

    except HTTPException:
        db.rollback()
        raise

    except DocumentTenantNotFoundError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except DocumentUploaderNotFoundError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except DocumentStorageError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except DocumentProcessingError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to save document metadata or chunks.",
        ) from exc

    except Exception as exc:
        db.rollback()

        # Preserve the document and its chunks if indexing fails.
        if document_committed and document is not None:
            try:
                db.refresh(document)
                update_document_status(
                    db=db,
                    document=document,
                    status="indexing_failed",
                )
                db.commit()
            except Exception:
                db.rollback()

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document was saved, but vector indexing failed.",
        ) from exc

    finally:
        if storage_key and not document_committed:
            try:
                delete_stored_file(storage_key)
            except OSError:
                pass

        await file.close()


@router.get(
    "/",
    response_model=list[DocumentResponse],
)
def list_documents_endpoint(
    tenant_id: UUID,
    db: Session = Depends(get_db),
):
    return get_documents_by_tenant(db, tenant_id)


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
def get_document_endpoint(
    tenant_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
):
    document = get_document_by_id(db, tenant_id, document_id)

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    return document


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document_endpoint(
    tenant_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
):
    document = get_document_by_id(db, tenant_id, document_id)

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    try:
        # Remove vectors before deleting the database record.
        delete_document_vectors(
            document_id=document.id,
            tenant_id=tenant_id,
        )

        delete_stored_file(document.storage_key)

        delete_document(db, tenant_id, document_id)

    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete the stored document.",
        ) from exc

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete the document and its vectors.",
        ) from exc

    return None
