from functools import lru_cache

from fastembed import TextEmbedding

from backend.app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_model() -> TextEmbedding:
    """
    Load and cache the configured FastEmbed model.
    """
    return TextEmbedding(
        model_name=settings.embedding_model,
        threads=1,
    )


def generate_embedding(text: str) -> list[float]:
    """
    Generate a normalized embedding for a single text.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text must be a non-empty string.")

    model = get_embedding_model()
    embedding = next(model.embed([text]))

    return embedding.tolist()


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Generate normalized embeddings for multiple texts.
    """
    if not texts:
        return []

    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("All texts must be non-empty strings.")

    model = get_embedding_model()
    embeddings = model.embed(texts, batch_size=32)

    return [embedding.tolist() for embedding in embeddings]
