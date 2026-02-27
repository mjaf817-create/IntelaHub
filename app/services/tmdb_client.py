import time
import httpx

from app.core.config import get_settings
from app.core.logging import logger
from app.services import cache_service

TMDB_BASE = "https://api.themoviedb.org/3"


def _auth_headers() -> dict:
    return {
        "Authorization": f"Bearer {get_settings().tmdb_read_token}",
        "Accept": "application/json",
    }


def fetch_genre_map() -> dict[int, str]:
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                f"{TMDB_BASE}/genre/movie/list",
                headers=_auth_headers(),
                params={"language": "en-US"},
            )
            resp.raise_for_status()
            genres = resp.json().get("genres", [])
            return {g["id"]: g["name"] for g in genres}
    except Exception as e:
        logger.error(f"Failed to fetch genre map: {e}")
        return {}


def fetch_popular_movies(total: int = 220) -> list[dict]:
    movies: list[dict] = []
    page = 1
    max_pages = (total // 20) + 3

    with httpx.Client(timeout=15.0) as client:
        while len(movies) < total and page <= max_pages:
            cached = cache_service.get_tmdb_page(page)
            if cached is not None:
                movies.extend(cached)
                page += 1
                continue

            try:
                resp = client.get(
                    f"{TMDB_BASE}/movie/popular",
                    headers=_auth_headers(),
                    params={"language": "en-US", "page": page},
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
                cache_service.set_tmdb_page(page, results)
                movies.extend(results)
                logger.info(f"TMDB page {page}: {len(results)} movies (total so far: {len(movies)})")
                page += 1
                time.sleep(0.25)

            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    logger.warning("TMDB rate limit — waiting 5s")
                    time.sleep(5)
                else:
                    logger.error(f"TMDB HTTP {e.response.status_code} on page {page}")
                    page += 1

            except Exception as e:
                logger.error(f"TMDB fetch error on page {page}: {e}")
                page += 1

    return movies[:total]


def fetch_movie_credits(movie_id: int) -> list[str]:
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                f"{TMDB_BASE}/movie/{movie_id}/credits",
                headers=_auth_headers(),
            )
            resp.raise_for_status()
            cast = resp.json().get("cast", [])
            return [member["name"] for member in cast[:8]]
    except Exception as e:
        logger.warning(f"Credits unavailable for movie {movie_id}: {e}")
        return []
