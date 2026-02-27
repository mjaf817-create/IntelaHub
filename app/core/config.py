from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    tmdb_api_key: str
    tmdb_read_token: str
    gemini_api_key: str

    chroma_persist_dir: str = "./chroma_db"
    chroma_collection_name: str = "movies"

    embedding_model: str = "gemini-embedding-001"
    llm_model: str = "gemini-2.5-flash"

    top_k_retrieval: int = 20
    top_k_final: int = 10

    # Re-ranking weights — must sum to 1.0. Override via .env to tune without code changes.
    rerank_semantic_weight: float = 0.50
    rerank_rating_weight: float = 0.30
    rerank_recency_weight: float = 0.20
    # Age (years) at which recency score hits zero. Default: a 40-year-old film scores 0 recency.
    rerank_recency_years: int = 40

    rate_limit_requests: int = 10
    cache_ttl: int = 3600
    memory_ttl: int = 1800

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
