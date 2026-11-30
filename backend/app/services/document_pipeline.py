
from dataclasses import dataclass
from pathlib import Path

from backend.app.services.document_processor import (
    DocumentProcessingError,
    extract_text,
)
from backend.app.services.text_cleaner import clean_text
from backend.app.services.text_chunker import TextChunk, chunk_text


@dataclass
class DocumentProcessingResult:
    """Contains the output of document processing."""

    extracted_text: str
    cleaned_text: str
    chunks: list[TextChunk]
    total_characters: int
    total_chunks: int


def process_document(
    file_path: str | Path,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> DocumentProcessingResult:
    """
    Execute the complete document processing pipeline.

    Steps:
        1. Extract text from the document.
        2. Clean and normalize extracted text.
        3. Split cleaned text into overlapping chunks.
        4. Return the processing result.
    """

    # Step 1: Extract text.
    extracted_text = extract_text(file_path)

    # Step 2: Clean extracted text.
    cleaned_text = clean_text(extracted_text)

    if not cleaned_text:
        raise DocumentProcessingError(
            "Document contains no usable text after cleaning."
        )

    # Step 3: Generate overlapping chunks.
    chunks = chunk_text(
        text=cleaned_text,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    if not chunks:
        raise DocumentProcessingError(
            "Document processing produced no text chunks."
        )

    # Step 4: Return structured results.
    return DocumentProcessingResult(
        extracted_text=extracted_text,
        cleaned_text=cleaned_text,
        chunks=chunks,
        total_characters=len(cleaned_text),
        total_chunks=len(chunks),
    )
