import pytest
from app.utils.filters import _regex_fallback


def test_genre_extraction():
    f = _regex_fallback("Best action movies ever made")
    assert f.genre == "action"


def test_year_after():
    f = _regex_fallback("Movies after 2018")
    assert f.min_year == 2018
    assert f.max_year is None


def test_year_before():
    f = _regex_fallback("Movies before 2010")
    assert f.max_year == 2010
    assert f.min_year is None


def test_decade():
    f = _regex_fallback("Great films from the 1990s")
    assert f.min_year == 1990
    assert f.max_year == 1999


def test_specific_year():
    f = _regex_fallback("movies from 2019")
    assert f.min_year == 2019
    assert f.max_year == 2019


def test_rating():
    f = _regex_fallback("rated above 7.5")
    assert f.min_rating == 7.5


def test_combined():
    f = _regex_fallback("comedy movies after 2015 rated above 8")
    assert f.genre == "comedy"
    assert f.min_year == 2015
    assert f.min_rating == 8.0


def test_no_filters():
    f = _regex_fallback("something good to watch")
    assert f.genre is None
    assert f.min_year is None
    assert f.max_year is None
    assert f.min_rating is None


def test_scifi_alias():
    f = _regex_fallback("Great sci-fi films")
    assert f.genre == "science fiction"
