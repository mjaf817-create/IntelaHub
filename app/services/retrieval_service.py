from app.core.config import get_settings
from app.core.logging import logger
from app.models.query import MovieResult, QueryFilters
from app.services import embedding_service
from app.services.vector_store import get_collection


def _genre_key(genre: str) -> str:
    return f"genre_{genre.lower().replace(' ', '_')}"


def _build_where(filters: QueryFilters) -> dict | None:
    """
    Use per-genre integer flags (genre_action=1, genre_crime=1, …) stored at
    ingestion time so ChromaDB's working $eq operator handles genre filtering
    at the DB level instead of the broken $contains.
    Year and rating use $gte/$lte which also work correctly.
    """
    conditions = []

    if filters.genre:
        conditions.append({_genre_key(filters.genre): {"$eq": 1}})
    if filters.min_year is not None:
        conditions.append({"release_year": {"$gte": filters.min_year}})
    if filters.max_year is not None:
        conditions.append({"release_year": {"$lte": filters.max_year}})
    if filters.min_rating is not None:
        conditions.append({"rating": {"$gte": filters.min_rating}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def _row_to_result(meta: dict, distance: float) -> MovieResult:
    genres = [g for g in meta.get("genres", "").split("|") if g]
    cast = [c for c in meta.get("cast", "").split("|") if c]
    return MovieResult(
        id=meta.get("movie_id", ""),
        title=meta.get("title", ""),
        overview="",
        genres=genres,
        cast=cast,
        release_year=meta.get("release_year", 0),
        rating=meta.get("rating", 0.0),
        relevance_score=round(1.0 - distance, 4),
    )


def hybrid_retrieve(query: str, filters: QueryFilters, top_k: int | None = None) -> list[MovieResult]:
    settings = get_settings()
    if top_k is None:
        top_k = settings.top_k_retrieval

    collection = get_collection()
    total_docs = collection.count()
    if total_docs == 0:
        logger.warning("Vector store is empty — run ingestion first")
        return []

    query_embedding = embedding_service.embed_query(query)
    if query_embedding is None:
        logger.error("Could not generate query embedding")
        return []

    where_clause = _build_where(filters)

    fetch_n = min(top_k, total_docs)

    query_params = {
        "query_embeddings": [query_embedding],
        "n_results": fetch_n,
        "include": ["metadatas", "distances"],
    }
    if where_clause:
        query_params["where"] = where_clause

    try:
        raw = collection.query(**query_params)
    except Exception as e:
        dropped = list(where_clause.keys()) if where_clause and "$and" not in where_clause else (
            [list(c.keys())[0] for c in where_clause.get("$and", [])] if where_clause else []
        )
        logger.warning(
            f"Filtered query failed ({e}) — dropping filters {dropped} and retrying unfiltered. "
            f"Results may not match the requested constraints."
        )
        query_params.pop("where", None)
        query_params["n_results"] = min(top_k, total_docs)
        raw = collection.query(**query_params)

    metadatas = raw.get("metadatas", [[]])[0]
    distances = raw.get("distances", [[]])[0]

    seen: set[str] = set()
    results: list[MovieResult] = []
    for meta, dist in zip(metadatas, distances):
        mid = meta.get("movie_id", "")
        if mid in seen:
            continue
        seen.add(mid)
        results.append(_row_to_result(meta, dist))

    return results[:top_k]
