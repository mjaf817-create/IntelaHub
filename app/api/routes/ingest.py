from collections import defaultdict

from fastapi import APIRouter, BackgroundTasks

from app.core.logging import logger
from app.services.ingestion_service import run_ingestion
from app.services.vector_store import get_collection

router = APIRouter()


@router.post("/ingest")
async def ingest_async(background_tasks: BackgroundTasks, total: int = 220):
    background_tasks.add_task(_ingest_task, total)
    return {"status": "ingestion_started", "total_requested": total}


@router.post("/ingest/sync")
async def ingest_sync(total: int = 220):
    result = run_ingestion(total)
    return {"status": "completed", **result}


@router.get("/stats")
async def db_stats():
    collection = get_collection()
    total_chunks = collection.count()

    if total_chunks == 0:
        return {"total_movies": 0, "total_chunks": 0}

    raw = collection.get(include=["metadatas"])
    all_meta = raw.get("metadatas", [])

    # Only look at the first chunk per movie to avoid double-counting
    movies = [m for m in all_meta if m.get("chunk_index", 0) == 0]

    genre_counts: dict[str, int] = defaultdict(int)
    year_counts: dict[str, int] = defaultdict(int)
    rating_buckets = {"0–4": 0, "4–6": 0, "6–7": 0, "7–8": 0, "8–9": 0, "9–10": 0}
    ratings = []

    for m in movies:
        for g in m.get("genres", "").split("|"):
            if g:
                genre_counts[g.title()] += 1

        year = m.get("release_year", 0)
        if year:
            decade = (year // 10) * 10
            year_counts[f"{decade}s"] += 1

        r = float(m.get("rating", 0))
        ratings.append(r)
        if r < 4:
            rating_buckets["0–4"] += 1
        elif r < 6:
            rating_buckets["4–6"] += 1
        elif r < 7:
            rating_buckets["6–7"] += 1
        elif r < 8:
            rating_buckets["7–8"] += 1
        elif r < 9:
            rating_buckets["8–9"] += 1
        else:
            rating_buckets["9–10"] += 1

    top_movies = sorted(movies, key=lambda m: float(m.get("rating", 0)), reverse=True)[:10]

    return {
        "total_movies": len(movies),
        "total_chunks": total_chunks,
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else 0,
        "genre_distribution": dict(sorted(genre_counts.items(), key=lambda x: x[1], reverse=True)),
        "year_distribution": dict(sorted(year_counts.items())),
        "rating_buckets": rating_buckets,
        "top_movies": [
            {
                "title": m.get("title", ""),
                "rating": m.get("rating", 0),
                "year": m.get("release_year", 0),
                "genres": [g.title() for g in m.get("genres", "").split("|") if g],
            }
            for m in top_movies
        ],
    }


def _ingest_task(total: int) -> None:
    try:
        result = run_ingestion(total)
        logger.info(f"Background ingestion finished: {result}")
    except Exception as e:
        logger.error(f"Background ingestion failed: {e}")
