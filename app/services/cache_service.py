import hashlib
import json
from cachetools import TTLCache

_embedding_cache: TTLCache | None = None
_query_cache: TTLCache | None = None
_tmdb_cache: TTLCache | None = None


def _get_embedding_cache() -> TTLCache:
    global _embedding_cache
    if _embedding_cache is None:
        from app.core.config import get_settings
        s = get_settings()
        _embedding_cache = TTLCache(maxsize=2000, ttl=s.cache_ttl)
    return _embedding_cache


def _get_query_cache() -> TTLCache:
    global _query_cache
    if _query_cache is None:
        from app.core.config import get_settings
        s = get_settings()
        _query_cache = TTLCache(maxsize=500, ttl=s.cache_ttl)
    return _query_cache


def _get_tmdb_cache() -> TTLCache:
    global _tmdb_cache
    if _tmdb_cache is None:
        from app.core.config import get_settings
        s = get_settings()
        _tmdb_cache = TTLCache(maxsize=200, ttl=s.cache_ttl)
    return _tmdb_cache


def cache_key(*args) -> str:
    payload = json.dumps(args, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def get_embedding(text: str) -> list[float] | None:
    return _get_embedding_cache().get(cache_key("emb", text))


def set_embedding(text: str, embedding: list[float]) -> None:
    _get_embedding_cache()[cache_key("emb", text)] = embedding


def get_query_result(key: str):
    return _get_query_cache().get(key)


def set_query_result(key: str, result) -> None:
    _get_query_cache()[key] = result


def get_tmdb_page(page: int) -> list | None:
    return _get_tmdb_cache().get(f"tmdb_{page}")


def set_tmdb_page(page: int, data: list) -> None:
    _get_tmdb_cache()[f"tmdb_{page}"] = data


def invalidate_query_cache() -> None:
    _get_query_cache().clear()


def get_cache_stats() -> dict:
    return {
        "embedding_cache": len(_get_embedding_cache()),
        "query_cache": len(_get_query_cache()),
        "tmdb_cache": len(_get_tmdb_cache()),
    }
