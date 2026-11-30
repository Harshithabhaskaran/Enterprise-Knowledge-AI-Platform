
from pathlib import Path

from pydantic import SecretStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Enterprise Knowledge AI Platform"
    app_version: str = "0.1.0"
    app_description: str = (
        "A multi-tenant enterprise knowledge and AI assistant platform."
    )

    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str

    # Document storage configuration
    storage_dir: Path = Path("data/uploads")
    max_upload_size: int = 10 * 1024 * 1024

    allowed_file_extensions: list[str] = [
        ".pdf",
        ".docx",
        ".txt",
    ]

    # Embedding configuration
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # Qdrant vector database configuration
    qdrant_storage_path: Path = Path("data/qdrant")
    qdrant_collection_name: str = "enterprise_document_chunks"

    # Retrieval quality configuration
    semantic_similarity_threshold: float = Field(
        default=0.30,
        ge=0.0,
        le=1.0,
    )

    # RAG context configuration
    rag_context_max_chars: int = Field(
        default=12000,
        ge=1000,
        le=100000,
    )

    # OpenRouter LLM configuration
    openrouter_api_key: SecretStr | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openai/gpt-4o-mini"
    openrouter_timeout: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
