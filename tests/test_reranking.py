import pytest
from app.models.query import MovieResult
from app.services.reranking_service import rerank


def _make_movie(id: str, rating: float, year: int, relevance: float) -> MovieResult:
    return MovieResult(
        id=id,
        title=f"Movie {id}",
        overview="",
        genres=["drama"],
        cast=[],
        release_year=year,
        rating=rating,
        relevance_score=relevance,
    )


def test_rerank_assigns_scores():
    movies = [
        _make_movie("a", rating=8.0, year=2022, relevance=0.9),
        _make_movie("b", rating=5.0, year=1990, relevance=0.5),
    ]
    ranked = rerank(movies, top_k=5)
    for m in ranked:
        assert m.rerank_score is not None


def test_rerank_orders_by_combined_score():
    high = _make_movie("high", rating=9.0, year=2023, relevance=0.95)
    low = _make_movie("low", rating=4.0, year=1985, relevance=0.3)
    ranked = rerank([low, high], top_k=5)
    assert ranked[0].id == "high"


def test_rerank_respects_top_k():
    movies = [_make_movie(str(i), 7.0, 2020, 0.7) for i in range(15)]
    ranked = rerank(movies, top_k=5)
    assert len(ranked) == 5
