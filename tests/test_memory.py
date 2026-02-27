import pytest
from app.models.query import QueryFilters
from app.services.memory_service import SessionMemory


def test_fresh_session_returns_new_filters():
    mem = SessionMemory()
    filters = QueryFilters(genre="action", min_year=2015)
    result = mem.resolve_query("action movies after 2015", filters)
    assert result.genre == "action"
    assert result.min_year == 2015


def test_followup_merges_last_filters():
    mem = SessionMemory()
    first = QueryFilters(genre="action", min_year=2010)
    mem.add_turn("action movies after 2010", first)

    # In the real pipeline, extract_filters() runs before resolve_query and
    # would pull "comedy" out of the query string. Simulate that here.
    followup = QueryFilters(genre="comedy")
    result = mem.resolve_query("what about those but with comedy", followup)
    assert result.genre == "comedy"
    assert result.min_year == 2010


def test_newer_bumps_min_year():
    mem = SessionMemory()
    first = QueryFilters(genre="thriller", min_year=2000)
    mem.add_turn("thriller movies after 2000", first)

    followup = QueryFilters()
    result = mem.resolve_query("show me newer ones", followup)
    assert result.min_year == 2005


def test_newer_shifts_window_when_only_max_year_set():
    # Bug: "comedy before 2017" → "newer?" was producing min_year=2021, max_year=2017
    mem = SessionMemory()
    first = QueryFilters(genre="comedy", max_year=2017)
    mem.add_turn("comedy movies before 2017", first)

    followup = QueryFilters()
    result = mem.resolve_query("newer?", followup)
    # Should open the window above 2017, not contradict it
    assert result.min_year == 2017
    assert result.max_year is None


def test_older_shifts_window_when_only_min_year_set():
    mem = SessionMemory()
    first = QueryFilters(genre="thriller", min_year=2010)
    mem.add_turn("thriller movies after 2010", first)

    followup = QueryFilters()
    result = mem.resolve_query("show me older ones", followup)
    assert result.max_year == 2010
    assert result.min_year is None


def test_history_ring_buffer():
    mem = SessionMemory()
    for i in range(12):
        mem.add_turn(f"query {i}", QueryFilters(min_year=2000 + i))
    assert len(mem.history) == 10
