"""check() says when a record model's height is far from the measured one."""

from dataclasses import replace
from importlib.resources import files

import pytest

pytest.importorskip("epsm_db")
from epsm_core import Weather
from test_school_studies import _schools

from epsm import Portfolio


@pytest.fixture(scope="module")
def weather():
    return Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")


def _hall(identifier, *, form, representative, eave=None, ridge=None):
    """A one-storey school building with the given measured heights."""
    (record,) = _schools(identifier)
    heights = tuple(
        dict(
            height,
            roof_form=form,
            representative_height_m=representative,
            eave_height_m=eave,
            ridge_height_m=ridge,
        )
        for height in record.heights
    )
    return replace(record, heights=heights)


def _with_values(record, **values):
    """The record with other values in its energy declaration."""
    rows = tuple(
        {**row, "raw_values": [str(values[row["source_field"]])]}
        if row["source_field"] in values
        else row
        for row in record.observations
    )
    return replace(record, observations=rows)


def _portfolio(weather, *records, **options):
    return Portfolio.from_stock(records, weather=weather, detail="record", **options)


def _warnings(portfolio):
    (row,) = portfolio.check().rows
    return " ".join(row["warnings"])


def _wall_height(portfolio):
    (building,) = portfolio
    return building.geometry.parts[0].storey_elevations_m[-1]


def test_a_hall_open_to_its_roof_is_pointed_out(weather):
    hall = _hall("h", form="pitched_ridge", eave=4, representative=6.5, ridge=9)
    portfolio = _portfolio(weather, hall)
    assert _wall_height(portfolio) == 4
    assert "4.0 m high, up to the eaves" in _warnings(portfolio)
    assert "contradict" not in _warnings(portfolio)


def test_heights_that_contradict_each_other_are_pointed_out(weather):
    hall = _hall("h", form="pitched_ridge", eave=4, representative=7, ridge=6)
    assert _wall_height(_portfolio(weather, hall)) == 7
    assert "7.0 m, above its own ridge at 6.0 m" in _warnings(_portfolio(weather, hall))
    hall = _hall("h", form="pitched_ridge", eave=4, representative=3, ridge=6)
    assert "3.0 m, below its own eaves at 4.0 m" in _warnings(_portfolio(weather, hall))


def test_a_hall_keeps_its_one_storey(weather):
    portfolio = _portfolio(weather, _hall("h", form="flat", representative=8))
    assert portfolio["h"].geometry.parts[0].storey_elevations_m == (0, 8)
    assert "height" not in _warnings(portfolio)


@pytest.mark.parametrize("form", ["flat", "pitched_ridge"])
def test_a_school_wrongly_recorded_with_one_storey_gets_its_storeys(weather, form):
    school = _hall("s", form=form, eave=9, representative=9, ridge=11)
    portfolio = _portfolio(weather, school)
    assert portfolio["s"].geometry.parts[0].floors == 1  # Atemp 90 m² on 100 m²

    school = _with_values(school, EgenAtemp=270)
    portfolio = _portfolio(weather, school)
    assert portfolio["s"].geometry.parts[0].floors == 3
    assert "storeys and heated area disagree" in _warnings(portfolio)
    portfolio = _portfolio(weather, school, storeys=1)
    assert portfolio["s"].geometry.parts[0].floors == 1  # the user knows better


def test_a_heated_basement_does_not_make_a_hall_two_storeys(weather):
    hall = _hall("h", form="flat", representative=8)
    hall = _with_values(hall, EgenAtemp=178, EgenAntalKallarplan=1)
    portfolio = _portfolio(weather, hall)
    assert portfolio["h"].geometry.parts[0].floors == 1
    assert "disagree" not in _warnings(portfolio)


def test_without_atemp_storeys_come_from_the_height(weather):
    hall = _hall("h", form="flat", representative=8)
    rows = [r for r in hall.observations if r["source_field"] != "EgenAtemp"]
    hall = replace(hall, observations=tuple(rows))
    assert hall.atemp_m2 is None
    models = _portfolio(weather, hall)
    assert models["h"].geometry.parts[0].floors == 3


def test_a_storey_too_tall_for_a_hall_is_split_and_pointed_out(weather):
    portfolio = _portfolio(weather, _hall("h", form="flat", representative=18))
    assert portfolio["h"].geometry.parts[0].floors == 6
    assert "storey count of 1, but the model has 6" in _warnings(portfolio)


def test_an_ordinary_school_has_no_height_warning(weather):
    school = _hall("h", form="pitched_ridge", eave=3, representative=4, ridge=5)
    assert "height" not in _warnings(_portfolio(weather, school))
    assert "height" not in _warnings(_portfolio(weather, *_schools("s-1")))


def test_the_storey_height_can_be_given(weather):
    hall = _hall("h", form="pitched_ridge", eave=4, representative=7, ridge=6)
    given = {"h": {"storeys": 1, "storey_height_m": 7.5}}
    portfolio = _portfolio(weather, hall, overrides=given)
    assert _wall_height(portfolio) == 7.5
    assert portfolio["h"].geometry.parts[0].floors == 1
    assert "height" not in _warnings(portfolio)
    assert any("7.5 m given" in text for text in portfolio.assumptions["h"])
    with pytest.raises(ValueError, match="positive height"):
        _portfolio(weather, hall, storey_height_m=-1)
