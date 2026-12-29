"""from_stock finds the weather from the buildings' place and declared year."""

from dataclasses import replace
from importlib.resources import files
from types import SimpleNamespace

import pytest

pytest.importorskip("epsm_db")
pytest.importorskip("pyproj")
from shapely.affinity import translate
from test_portfolio_journey import _declared
from test_record_building import _record

from epsm import Portfolio, _stock_weather

EPW = files("epsm_rc") / "data/epw/goteborg.epw"


@pytest.fixture
def requests(monkeypatch):
    """Record what would be asked of smhi2epw; nothing is downloaded."""
    asked = []

    def file(latitude, longitude, year):
        asked.append((latitude, longitude, year))
        return SimpleNamespace(path=EPW, status="final")

    monkeypatch.setattr(_stock_weather, "_weather_file", file)
    return asked


def _flats(identifier, first="2207", last="2306", east_m=0):
    record = _declared(
        _record("multi_family", 1977, storeys=3),
        identifier,
        EgiFjarrvarmeUPPV=27000,
        EgiForstaArManad=first,
        EgiSistaArManad=last,
    )
    # In central Gothenburg, in SWEREF 99 TM.
    x, y = record.geometry.centroid.x, record.geometry.centroid.y
    moved = translate(record.geometry, 319000 - x + east_m, 6400000 - y)
    return replace(record, geometry=moved)


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_weather_comes_from_the_records(requests, detail):
    records = [_flats("a", "2101", "2112"), _flats("b", "2107", "2206")]
    options = {"heating": "district_heat"}
    portfolio = Portfolio.from_stock(records, detail=detail, **options)
    ((latitude, longitude, year),) = requests
    assert (latitude, longitude) == pytest.approx((57.7, 11.96), abs=0.05)
    assert year == 2021
    for notes in portfolio.assumptions.values():
        (note,) = [text for text in notes if text.startswith("Weather:")]
        assert "2021" in note and "18 of 24" in note
        # Labelled exports hide the place, so the note must not give it.
        assert str(latitude) not in note


def test_a_year_is_enough(requests):
    record = _flats("a", first="", last="")
    notes = Portfolio.from_stock([record], weather=2020).assumptions["a"]
    assert requests[0][2] == 2020
    assert any("the year you gave" in text for text in notes)


def test_your_own_file_is_used_as_it_is(requests):
    notes = Portfolio.from_stock([_flats("a")], weather=EPW).assumptions["a"]
    assert requests == []
    assert not any(text.startswith("Weather:") for text in notes)


def test_the_later_year_wins_when_two_are_equal(requests):
    Portfolio.from_stock([_flats("a", "2207", "2306")])
    assert requests[0][2] == 2023


def test_buildings_far_apart_need_their_own_weather(requests):
    with pytest.raises(ValueError, match="too far apart for one weather file"):
        Portfolio.from_stock([_flats("a"), _flats("b", east_m=80_000)])
    assert requests == []


def test_no_declared_period_asks_for_the_year(requests):
    record = replace(_flats("a"), certificates=(), observations=())
    with pytest.raises(ValueError, match="weather=2022"):
        Portfolio.from_stock([record])
    with pytest.raises(ValueError, match="weather=2022"):
        Portfolio.from_stock([_flats("b", "2201", "2206")])
    with pytest.raises(ValueError, match="footprint"):
        Portfolio.from_stock([replace(record, geometry=None)], weather=2022)
