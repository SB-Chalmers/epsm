# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""Package definitions, archetype heating and evaluate()'s failure handling."""

from importlib.resources import files

import pytest

pytest.importorskip("epsm_rc")
from epsm_core import Weather
from shapely.geometry import box

import epsm
from epsm import Portfolio, RenovationPackage
from epsm.evaluate import _catalogues, evaluate
from epsm.portfolio import building_from_archetype

FACTORS = {"district_heat": 0.056, "electricity": 0.037}
WALL = "insulate_wall.stone_wool_100"
THICK_WALL = "insulate_wall.stone_wool_200"


@pytest.fixture(scope="module")
def weather():
    return Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")


def _house(identifier="house", **changes):
    options = dict(
        footprint=box(0, 0, 12, 9),
        category="single_family",
        construction_year=1975,
        storeys=2,
        storey_height_m=2.7,
        identifier=identifier,
    )
    options.update(changes)
    return options


@pytest.fixture(scope="module")
def portfolio(weather):
    return Portfolio.from_archetypes([_house("house"), _house("twin")], weather=weather)


def test_a_portfolio_lists_its_buildings_in_order(portfolio):
    buildings = portfolio.buildings
    assert [building.identifier for building in buildings] == ["house", "twin"]
    assert all(isinstance(building, epsm.Building) for building in buildings)
    assert buildings[1] is portfolio["twin"]


@pytest.mark.parametrize(
    ("measures", "error", "message"),
    [
        ([], ValueError, "at least one measure"),
        ([WALL, WALL], ValueError, "cannot repeat a measure"),
        ([[]], ValueError, "list of alternative IDs"),
        ([[WALL, " "]], ValueError, "list of alternative IDs"),
        ([[WALL, WALL]], ValueError, "Repeated alternative"),
        ([42], TypeError, "not int"),
    ],
)
def test_a_badly_defined_package_is_refused(measures, error, message):
    with pytest.raises(error, match=message):
        RenovationPackage("Walls", measures)


def test_a_package_needs_a_name():
    with pytest.raises(ValueError, match="needs a name"):
        RenovationPackage("  ", [WALL])


def test_measure_ids_name_the_first_alternative_of_each_step():
    package = RenovationPackage("Walls", [[THICK_WALL, WALL], "replace_window.u_0_90"])
    assert package.measure_ids == (THICK_WALL, "replace_window.u_0_90")
    assert RenovationPackage("One", WALL).measure_ids == (WALL,)


def test_an_unknown_ready_made_package_lists_the_ones_that_exist():
    with pytest.raises(ValueError, match="envelope"):
        RenovationPackage.standard("solar_roof")


def test_the_first_fitting_alternative_is_applied(portfolio):
    _, renovations = _catalogues()
    package = RenovationPackage("Walls", [["no_such.measure", WALL]])
    with pytest.raises(ValueError, match="no_such.measure"):
        package.apply(portfolio["house"], renovations=renovations)
    applied = RenovationPackage("Walls", [[THICK_WALL, WALL]]).apply(
        portfolio["house"], renovations=renovations
    )
    assert applied.applied[0] == THICK_WALL
    assert WALL not in applied.applied
    assert not applied.not_applicable


def test_a_second_measure_on_the_same_walls_is_skipped(portfolio):
    _, renovations = _catalogues()
    applied = RenovationPackage("Walls twice", [WALL, THICK_WALL]).apply(
        portfolio["house"], renovations=renovations
    )
    assert applied.applied[0] == WALL
    assert THICK_WALL not in applied.applied
    assert len(applied.not_applicable) == 1
    assert applied.not_applicable[0].startswith(THICK_WALL)
    assert "already renovated" in applied.not_applicable[0]


def test_a_heat_pump_archetype_gets_the_template_delivery():
    building, assumptions = building_from_archetype(**_house(), heating="heat_pump")
    heating = building.hvac.delivery.heating
    assert heating.carrier == "heat_pump"
    assert heating.heat_pump_cop is not None
    assert any("seasonal COP" in text for text in assumptions)
    assert building.assumptions == assumptions


def test_an_unknown_heating_is_refused():
    with pytest.raises(ValueError, match="heating is 'district_heat'"):
        building_from_archetype(**_house(), heating="peat")


def test_evaluate_accepts_one_package_and_rejects_bad_options(portfolio, tmp_path):
    walls = RenovationPackage("Walls", [WALL])
    with pytest.raises(ValueError, match="unique identifiers"):
        evaluate(
            [portfolio["house"], portfolio["house"]],
            walls,
            weather=portfolio.weather,
            directory=tmp_path,
        )
    for workers in (0, 1.5, True):
        with pytest.raises(ValueError, match="workers"):
            portfolio.evaluate(walls, workers=workers, directory=tmp_path)
    for rate in (-0.01, 1.0, True):
        with pytest.raises(ValueError, match="discount_rate"):
            portfolio.evaluate(walls, discount_rate=rate, directory=tmp_path)
    assert not list(tmp_path.iterdir())

    single = epsm.Portfolio([portfolio["house"]], weather=portfolio.weather)
    rows = single.evaluate(walls, factors=FACTORS, directory=tmp_path).rows
    assert [row["package"] for row in rows] == ["Baseline", "Walls"]


def _failing(monkeypatch, fail):
    """Make Building.simulate raise when ``fail(building, call)`` is true."""
    original = epsm.Building.simulate
    calls = {}

    def simulate(self, *args, **kwargs):
        call = calls[self.identifier] = calls.get(self.identifier, 0) + 1
        if fail(self, call):
            raise RuntimeError("solver diverged")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(epsm.Building, "simulate", simulate)


def test_a_failed_baseline_fails_only_that_building(portfolio, monkeypatch, tmp_path):
    _failing(monkeypatch, lambda building, call: building.identifier == "twin")
    out = portfolio.evaluate(
        RenovationPackage("Walls", [WALL]), factors=FACTORS, directory=tmp_path
    )
    twin = out.filter(building="twin").rows
    assert {row["status"] for row in twin} == {"failed"}
    assert all(row["delivered_kwh"] is None for row in twin)
    assert (
        "Baseline simulation failed: RuntimeError: solver diverged"
        in (twin[0]["missing"][0])
    )
    house = out.filter(building="house").rows
    assert all(row["status"] != "failed" for row in house)
    assert house[0]["delivered_kwh"] > 0


def test_a_failed_package_run_keeps_the_baseline(portfolio, monkeypatch, tmp_path):
    _failing(
        monkeypatch, lambda building, call: building.identifier == "house" and call > 1
    )
    out = portfolio.evaluate(
        RenovationPackage("Walls", [WALL]), factors=FACTORS, directory=tmp_path
    )
    baseline, walls = out.filter(building="house").rows
    assert baseline["status"] != "failed" and baseline["delivered_kwh"] > 0
    assert walls["status"] == "failed"
    assert walls["missing"] == ("Simulation failed: RuntimeError: solver diverged",)
    assert out.filter(building="twin").rows[1]["status"] != "failed"
