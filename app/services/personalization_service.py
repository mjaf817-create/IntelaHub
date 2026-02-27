from app.models.query import MovieResult, UserPreferences

_GENRE_BOOST = 0.10
_ACTOR_BOOST = 0.15
_RATING_BOOST = 0.05


def apply_personalization(
    results: list[MovieResult],
    preferences: UserPreferences | None,
) -> list[MovieResult]:
    if not preferences:
        return results

    for movie in results:
        boost = 0.0
        movie_genres = {g.lower() for g in movie.genres}
        movie_cast = {c.lower() for c in movie.cast}

        for genre in preferences.preferred_genres:
            if genre.lower() in movie_genres:
                boost += _GENRE_BOOST

        for actor in preferences.preferred_actors:
            actor_lower = actor.lower()
            if any(actor_lower in c for c in movie_cast):
                boost += _ACTOR_BOOST

        if preferences.min_rating and movie.rating >= preferences.min_rating:
            boost += _RATING_BOOST

        movie.relevance_score = min(1.0, round(movie.relevance_score + boost, 4))

    return sorted(results, key=lambda m: m.relevance_score, reverse=True)
