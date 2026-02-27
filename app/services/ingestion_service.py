from app.core.logging import logger
from app.models.movie import Movie
from app.services import cache_service, embedding_service, tmdb_client
from app.services.vector_store import get_collection
from app.utils.chunking import chunk_movie


def _normalize(raw: dict, cast: list[str], genre_map: dict[int, str]) -> Movie | None:
    try:
        genre_names = [genre_map.get(gid, "Unknown") for gid in raw.get("genre_ids", [])]
        release_date = raw.get("release_date") or ""
        release_year = int(release_date[:4]) if len(release_date) >= 4 else 0

        return Movie(
            id=str(raw["id"]),
            title=raw.get("title") or "Unknown",
            overview=raw.get("overview") or "",
            genres=genre_names,
            cast=cast,
            release_year=release_year,
            rating=round(float(raw.get("vote_average") or 0.0), 1),
        )
    except Exception as e:
        logger.warning(f"Normalization failed for {raw.get('id', '?')}: {e}")
        return None


def run_ingestion(total_movies: int = 220) -> dict:
    collection = get_collection()
    genre_map = tmdb_client.fetch_genre_map()
    raw_movies = tmdb_client.fetch_popular_movies(total_movies)
    logger.info(f"Fetched {len(raw_movies)} raw movies from TMDB")

    existing_ids = set(collection.get(include=[])["ids"])

    ingested = skipped = failed = 0

    for raw in raw_movies:
        movie_id = str(raw.get("id", ""))
        if f"{movie_id}_0" in existing_ids:
            skipped += 1
            continue

        cast = tmdb_client.fetch_movie_credits(int(movie_id))
        movie = _normalize(raw, cast, genre_map)
        if not movie:
            failed += 1
            continue

        chunks = chunk_movie(movie)
        movie_stored = False

        for chunk in chunks:
            embedding = embedding_service.embed_text(chunk.text)
            if embedding is None:
                logger.warning(f"Skipping {chunk.chunk_id}: embedding failed")
                continue

            collection.upsert(
                ids=[chunk.chunk_id],
                embeddings=[embedding],
                documents=[chunk.text],
                metadatas=[chunk.metadata],
            )
            movie_stored = True

        if movie_stored:
            ingested += 1
            if ingested % 25 == 0:
                logger.info(f"Progress: {ingested} ingested, {skipped} skipped, {failed} failed")
        else:
            failed += 1

    cache_service.invalidate_query_cache()
    logger.info(f"Ingestion complete — ingested: {ingested}, skipped: {skipped}, failed: {failed}")
    return {"ingested": ingested, "skipped": skipped, "failed": failed, "total_fetched": len(raw_movies)}
