
import uuid
from pathlib import Path

from fastapi import UploadFile

from backend.app.core.config import settings


class DocumentStorageError(Exception):
    """Raised when document storage operations fail."""


async def save_uploaded_file(
    file: UploadFile,
) -> tuple[str, int]:
    """
    Save an uploaded file using a generated UUID filename.

    Returns:
        A tuple containing the storage key and file size.
    """

    original_filename = Path(file.filename or "").name

    if not original_filename:
        raise DocumentStorageError("A valid filename is required.")

    extension = Path(original_filename).suffix.lower()

    if extension not in settings.allowed_file_extensions:
        raise DocumentStorageError(
            "Unsupported file format. Allowed formats: PDF, DOCX, TXT."
        )

    storage_directory = settings.storage_dir
    storage_directory.mkdir(parents=True, exist_ok=True)

    storage_filename = f"{uuid.uuid4().hex}{extension}"
    storage_path = storage_directory / storage_filename

    file_size = 0
    max_size = settings.max_upload_size

    try:
        with storage_path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                file_size += len(chunk)

                if file_size > max_size:
                    raise DocumentStorageError(
                        "File exceeds the maximum upload size of 10 MB."
                    )

                destination.write(chunk)

        if file_size == 0:
            raise DocumentStorageError("Uploaded file is empty.")

        return str(storage_path), file_size

    except Exception:
        storage_path.unlink(missing_ok=True)
        raise

    finally:
        await file.close()


def delete_stored_file(storage_key: str) -> None:
    """Delete a stored file safely."""

    storage_directory = settings.storage_dir.resolve()
    storage_path = Path(storage_key).resolve()

    if not storage_path.is_relative_to(storage_directory):
        raise DocumentStorageError("Invalid document storage path.")

    storage_path.unlink(missing_ok=True)
