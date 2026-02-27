from datetime import datetime

from app.models.query import MovieResult

# Words that signal the user wants old/classic films.
# When detected, the recency penalty is removed and its weight is added to semantic.
_VINTAGE_KEYWORDS = {
    "classic", "old", "vintage", "retro", "golden age",
    "silent", "noir", "early", "original", "ancient", "timeless",
}


def _is_vintage_query(query: str) -> bool:
    q = query.lower()
    return any(kw in q for kw in _VINTAGE_KEYWORDS)


def _heuristic_score(
    movie: MovieResult,
    semantic_w: float,
    rating_w: float,
    recency_w: float,
    recency_years: int,
) -> float:
    current_year = datetime.now().year   # computed per-call, never stale across year boundaries
    rating_norm  = movie.rating / 10.0
    years_old    = max(0, current_year - movie.release_year)
    recency_norm = max(0.0, 1.0 - (years_old / recency_years))

    return (
        semantic_w * movie.relevance_score
        + rating_w * rating_norm
        + recency_w * recency_norm
    )


def rerank(results: list[MovieResult], query: str = "", top_k: int | None = None) -> list[MovieResult]:
    from app.core.config import get_settings
    s = get_settings()

    if top_k is None:
        top_k = s.top_k_final

    semantic_w   = s.rerank_semantic_weight
    rating_w     = s.rerank_rating_weight
    recency_w    = s.rerank_recency_weight
    recency_years = s.rerank_recency_years

    # Vintage queries: penalising old films for being old is wrong.
    # Redistribute the recency weight to semantic so ranking stays meaningful.
    if _is_vintage_query(query):
        semantic_w += recency_w
        recency_w   = 0.0

    for movie in results:
        movie.rerank_score = round(
            _heuristic_score(movie, semantic_w, rating_w, recency_w, recency_years), 4
        )

    return sorted(results, key=lambda m: m.rerank_score, reverse=True)[:top_k]
