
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

    # CORS
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    database_url: str

    # Document storage
    storage_dir: Path = Path("data/uploads")
    max_upload_size: int = 10 * 1024 * 1024

    allowed_file_extensions: list[str] = [
        ".pdf",
        ".docx",
        ".txt",
    ]

    # Embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # Qdrant
    qdrant_storage_path: Path = Path("data/qdrant")
    qdrant_collection_name: str = "enterprise_document_chunks"
    qdrant_url: str | None = None
    qdrant_api_key: SecretStr | None = None

    # Retrieval
    semantic_similarity_threshold: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
    )

    # RAG context
    rag_context_max_chars: int = Field(
        default=12000,
        ge=1000,
        le=100000,
    )

    # Gemini - Primary LLM provider
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_base_url: str = (
        "https://generativelanguage.googleapis.com/v1beta"
    )
    gemini_timeout: int = 60

    # OpenRouter - Fallback LLM provider
    openrouter_api_key: SecretStr | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openrouter/free"
    openrouter_timeout: int = 60

    # JWT authentication
    jwt_secret_key: SecretStr = SecretStr(
        "development-only-change-this-secret-before-deployment"
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(
        default=30,
        ge=5,
        le=1440,
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
