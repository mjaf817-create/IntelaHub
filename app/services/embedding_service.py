from google import genai
from google.genai import types

from app.core.config import get_settings
from app.core.logging import logger
from app.services import cache_service

_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=get_settings().gemini_api_key)
    return _client


def embed_text(text: str) -> list[float] | None:
    cached = cache_service.get_embedding(text)
    if cached is not None:
        return cached

    try:
        result = _get_client().models.embed_content(
            model=get_settings().embedding_model,
            contents=text,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
        )
        embedding = list(result.embeddings[0].values)
        cache_service.set_embedding(text, embedding)
        return embedding
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        return None


def embed_query(text: str) -> list[float] | None:
    cache_key = f"query:{text}"
    cached = cache_service.get_embedding(cache_key)
    if cached is not None:
        return cached

    try:
        result = _get_client().models.embed_content(
            model=get_settings().embedding_model,
            contents=text,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
        )
        embedding = list(result.embeddings[0].values)
        cache_service.set_embedding(cache_key, embedding)
        return embedding
    except Exception as e:
        logger.error(f"Query embedding failed: {e}")
        return None


def embed_batch(texts: list[str]) -> list[list[float] | None]:
    """Embed a list of texts one by one. Each result is individually cached."""
    return [embed_text(t) for t in texts]
