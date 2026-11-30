
from pathlib import Path

from docx import Document as WordDocument
from pypdf import PdfReader


class DocumentProcessingError(Exception):
    """Raised when document text extraction fails."""


def extract_text_from_pdf(file_path: Path) -> str:
    """Extract text from a PDF document."""

    try:
        reader = PdfReader(str(file_path))

        if reader.is_encrypted:
            raise DocumentProcessingError(
                "Encrypted PDF files are not supported."
            )

        pages = []

        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text)

        return "\n\n".join(pages)

    except DocumentProcessingError:
        raise
    except Exception as exc:
        raise DocumentProcessingError(
            "Could not extract text from the PDF document."
        ) from exc


def extract_text_from_docx(file_path: Path) -> str:
    """Extract text from a Word document."""

    try:
        document = WordDocument(str(file_path))

        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]

        table_text = []

        for table in document.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]

                if cells:
                    table_text.append(" | ".join(cells))

        return "\n\n".join(paragraphs + table_text)

    except Exception as exc:
        raise DocumentProcessingError(
            "Could not extract text from the DOCX document."
        ) from exc


def extract_text_from_txt(file_path: Path) -> str:
    """Extract text from a plain text document."""

    try:
        return file_path.read_text(encoding="utf-8")

    except UnicodeDecodeError as exc:
        raise DocumentProcessingError(
            "The TXT document must use UTF-8 encoding."
        ) from exc

    except OSError as exc:
        raise DocumentProcessingError(
            "Could not read the TXT document."
        ) from exc


def extract_text(file_path: str | Path) -> str:
    """Extract text based on the document file extension."""

    path = Path(file_path)
    extension = path.suffix.lower()

    if not path.is_file():
        raise DocumentProcessingError(
            "The document file does not exist."
        )

    if extension == ".pdf":
        extracted_text = extract_text_from_pdf(path)

    elif extension == ".docx":
        extracted_text = extract_text_from_docx(path)

    elif extension == ".txt":
        extracted_text = extract_text_from_txt(path)

    else:
        raise DocumentProcessingError(
            "Unsupported document format."
        )

    if not extracted_text.strip():
        raise DocumentProcessingError(
            "No extractable text was found in the document."
        )

    return extracted_text
