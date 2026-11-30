
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Question to ask the enterprise knowledge assistant.",
    )
    limit: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of retrieved document chunks.",
    )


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
