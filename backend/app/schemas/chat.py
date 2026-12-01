
from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=5000)
    limit: int = Field(default=5, ge=1, le=20)
    document_id: UUID | None = None


class ChatCitation(BaseModel):
    citation_id: int
    document_id: str
    filename: str
    chunk_id: str
    chunk_index: int
    retrieval_sources: list[str]


class ChatResponse(BaseModel):
    answer: str
    citations: list[ChatCitation] = Field(default_factory=list)
