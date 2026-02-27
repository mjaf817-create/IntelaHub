import uuid
from cachetools import TTLCache

from app.models.query import QueryAnalysis, QueryFilters, UserPreferences

_sessions: TTLCache | None = None


def _year_shift(min_year: int | None, max_year: int | None) -> int:
    """How many years to move when user says 'newer' or 'older'.
    Scales with the current window: wide windows shift more, narrow ones shift less.
    Falls back to 5 years when there's no window to measure."""
    if min_year and max_year:
        return max(5, (max_year - min_year) // 2)
    return 5


def _get_sessions() -> TTLCache:
    global _sessions
    if _sessions is None:
        from app.core.config import get_settings
        _sessions = TTLCache(maxsize=1000, ttl=get_settings().memory_ttl)
    return _sessions


class SessionMemory:
    def __init__(self):
        self.history: list[dict] = []
        self.last_filters = QueryFilters()
        self.preferences = UserPreferences()

    def add_turn(self, query: str, filters: QueryFilters) -> None:
        self.history.append({"query": query, "filters": filters.model_dump()})
        self.last_filters = filters
        if len(self.history) > 10:
            self.history.pop(0)

    def resolve_query(
        self,
        query: str,
        new_filters: QueryFilters,
        analysis: QueryAnalysis | None = None,
    ) -> QueryFilters:
        # Primary: LLM-detected follow-up. Fallback: keyword scan (used when LLM is unavailable).
        if analysis is not None:
            is_followup = analysis.is_followup
        else:
            _KEYWORDS = {
                "newer", "older", "those", "them", "same", "also", "instead",
                "more", "recent", "earlier", "what about", "how about",
                "similar", "like that", "like those", "like them",
                "another", "other", "else", "again", "but",
            }
            is_followup = any(kw in query.lower() for kw in _KEYWORDS)

        if not is_followup or not self.history:
            return new_filters

        # Start from last turn's filters and apply whatever the new query specifies on top
        merged = self.last_filters.model_copy()
        if new_filters.genre:
            merged.genre = new_filters.genre
        if new_filters.min_year is not None:
            merged.min_year = new_filters.min_year
        if new_filters.max_year is not None:
            merged.max_year = new_filters.max_year
        if new_filters.min_rating is not None:
            merged.min_rating = new_filters.min_rating

        # Year direction: prefer LLM semantic result, fall back to keyword scan
        direction = analysis.year_direction if analysis else None
        if direction is None:
            q = query.lower()
            if "newer" in q or "more recent" in q:
                direction = "newer"
            elif "older" in q or "earlier" in q:
                direction = "older"

        if direction == "newer":
            shift = _year_shift(merged.min_year, merged.max_year)
            if merged.min_year:
                merged.min_year += shift
            elif merged.max_year:
                merged.min_year = merged.max_year
                merged.max_year = None
            else:
                from datetime import datetime
                merged.min_year = datetime.now().year - shift
        elif direction == "older":
            shift = _year_shift(merged.min_year, merged.max_year)
            if merged.max_year:
                merged.max_year -= shift
            elif merged.min_year:
                merged.max_year = merged.min_year
                merged.min_year = None

        return merged


def get_or_create_session(session_id: str | None) -> tuple[str, SessionMemory]:
    sessions = _get_sessions()
    if session_id and session_id in sessions:
        return session_id, sessions[session_id]
    sid = session_id or str(uuid.uuid4())
    memory = SessionMemory()
    sessions[sid] = memory
    return sid, memory


def save_session(session_id: str, memory: SessionMemory) -> None:
    _get_sessions()[session_id] = memory
