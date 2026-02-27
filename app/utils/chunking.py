from app.models.movie import Movie, MovieChunk

MAX_CHUNK_WORDS = 400

KNOWN_GENRES = [
    "action", "adventure", "animation", "comedy", "crime", "documentary",
    "drama", "family", "fantasy", "history", "horror", "music", "mystery",
    "romance", "science fiction", "thriller", "war", "western",
]


def build_movie_text(movie: Movie) -> str:
    genres = ", ".join(movie.genres) if movie.genres else "Unknown"
    cast = ", ".join(movie.cast[:5]) if movie.cast else "Unknown"
    return (
        f"Title: {movie.title}\n"
        f"Year: {movie.release_year}\n"
        f"Rating: {movie.rating}/10\n"
        f"Genres: {genres}\n"
        f"Cast: {cast}\n"
        f"Overview: {movie.overview}"
    )


def genre_flags(genres_lower: list[str]) -> dict:
    """Return {genre_<name>: 1|0} for every genre in KNOWN_GENRES."""
    return {
        f"genre_{g.replace(' ', '_')}": (1 if g in genres_lower else 0)
        for g in KNOWN_GENRES
    }


def _base_metadata(movie: Movie, chunk_index: int) -> dict:
    genres_lower = [g.lower() for g in movie.genres]
    base = {
        "movie_id": movie.id,
        "title": movie.title,
        "genres": "|".join(genres_lower),
        "cast": "|".join(c.lower() for c in movie.cast[:5]),
        "release_year": movie.release_year,
        "rating": movie.rating,
        "chunk_index": chunk_index,
    }
    base.update(genre_flags(genres_lower))
    return base


def chunk_movie(movie: Movie) -> list[MovieChunk]:
    text = build_movie_text(movie)
    words = text.split()

    if len(words) <= MAX_CHUNK_WORDS:
        return [
            MovieChunk(
                movie_id=movie.id,
                chunk_id=f"{movie.id}_0",
                text=text,
                metadata=_base_metadata(movie, 0),
            )
        ]

    # For movies with long overviews, build a short context anchor to prepend to every non-first
    # chunk so that semantic retrieval still works even when a chunk has no title or genre text.
    genres_str = ", ".join(movie.genres[:3]) if movie.genres else "Unknown"
    context_anchor = f"[{movie.title}, {movie.release_year}, {genres_str}] "

    chunks = []
    for i, start in enumerate(range(0, len(words), MAX_CHUNK_WORDS)):
        chunk_text = " ".join(words[start : start + MAX_CHUNK_WORDS])
        if i > 0:
            chunk_text = context_anchor + chunk_text
        chunks.append(
            MovieChunk(
                movie_id=movie.id,
                chunk_id=f"{movie.id}_{i}",
                text=chunk_text,
                metadata=_base_metadata(movie, i),
            )
        )
    return chunks
