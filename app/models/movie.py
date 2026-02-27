from pydantic import BaseModel


class Movie(BaseModel):
    id: str
    title: str
    overview: str
    genres: list[str]
    cast: list[str]
    release_year: int
    rating: float


class MovieChunk(BaseModel):
    movie_id: str
    chunk_id: str
    text: str
    metadata: dict
