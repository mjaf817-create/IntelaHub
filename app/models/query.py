from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class QueryAnalysis(BaseModel):
    """Result of the unified LLM call that runs before every query.
    Combines safety check + filter extraction + semantic follow-up detection."""
    safe: bool = True
    is_followup: bool = False
    year_direction: Optional[Literal["newer", "older"]] = None
    genre: Optional[str] = None
    min_year: Optional[int] = None
    max_year: Optional[int] = None
    min_rating: Optional[float] = None


class QueryFilters(BaseModel):
    genre: Optional[str] = None
    min_year: Optional[int] = None
    max_year: Optional[int] = None
    min_rating: Optional[float] = None


class UserPreferences(BaseModel):
    preferred_genres: list[str] = []
    preferred_actors: list[str] = []
    min_rating: Optional[float] = None


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    session_id: Optional[str] = None
    preferences: Optional[UserPreferences] = None
    filters: Optional[QueryFilters] = None

    @field_validator("query")
    @classmethod
    def strip_query(cls, v: str) -> str:
        return v.strip()


class MovieResult(BaseModel):
    id: str
    title: str
    overview: str
    genres: list[str]
    cast: list[str]
    release_year: int
    rating: float
    relevance_score: float
    rerank_score: Optional[float] = None


class QueryResponse(BaseModel):
    query: str
    filters_applied: dict
    results: list[MovieResult]
    session_id: Optional[str] = None
