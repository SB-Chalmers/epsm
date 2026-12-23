"""Schools can be built, and check() says what a researcher should look at first."""

import subprocess
import sys
from dataclasses import replace
from importlib.resources import files

import pytest

pytest.importorskip("epsm_db")
from epsm_core import Weather
from shapely.geometry import box
from test_record_building import _record

from epsm import Portfolio
from epsm._engines import resolve_engine_options


@pytest.fixture(scope="module")
def weather():
    return Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")


def _outline(category, **more):
    return dict(
        footprint=box(0, 0, 40, 20),
        category=category,
        construction_year=1975,
        storeys=1,
        storey_height_m=3.5,
        **more,
    )


def _schools(*identifiers, purposes=()):
    record = _record("school", 1975)
    facts = {**record.facts, "purposes": purposes}
    return [replace(record, building_id=i, facts=facts) for i in identifiers]


def test_default_ground_model_does_not_depend_on_install_metadata(monkeypatch):
    expected = resolve_engine_options("epsm_rc", {})
    assert expected[0]["settings"].ground_policy.value.startswith("iso13370")
    monkeypatch.setattr("epsm_core.engines.entry_points", lambda **_: [])
    assert resolve_engine_options("epsm_rc", {}) == expected


def test_an_rc_without_its_engine_is_an_error_not_another_ground_model(monkeypatch):
    monkeypatch.setattr("epsm_core.engines.entry_points", lambda **_: [])
    monkeypatch.setitem(sys.modules, "epsm_rc.engine", None)
    with pytest.raises(ImportError, match="force-reinstall epsm_rc"):
        resolve_engine_options("epsm_rc", {})


@pytest.mark.parametrize("category", ["school", "office"])
def test_schools_and_offices_need_no_calendar(weather, tmp_path, category):
    portfolio = Portfolio.from_archetypes([_outline(category)], weather=weather)
    assert portfolio.check()
    (assumptions,) = portfolio.assumptions.values()
    assert any("weekdays spread evenly" in text for text in assumptions)
    row = portfolio.evaluate([], directory=tmp_path).rows[0]
    assert row["status"] == "complete", row["missing"]


def test_active_dates_can_be_given(weather):
    from epsm.record_assembly import _active_dates

    dates = _active_dates(weather.climate.calendar_year, 220, school=True)
    portfolio = Portfolio.from_archetypes(
        [_outline("school"), _outline("multi_family")],
        weather=weather,
        active_dates=dates,
    )
    assert "In use on the 220 days given" in portfolio.assumptions["building-1"]
    with pytest.raises(ValueError, match="220"):
        Portfolio.from_archetypes(
            [_outline("school")], weather=weather, active_dates=dates[:9]
        )


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_check_warns_when_measured_use_is_not_available(weather, detail):
    records = _schools("s-1")
    normal = Portfolio.from_stock(records, weather=weather, detail=detail)
    assert "measured use" not in repr(normal.check().table())
    measured = Portfolio.from_stock(
        records, weather=weather, detail=detail, use="measured"
    )
    report = measured.check()
    assert report.ready and "1 with warnings" in repr(report)
    assert "Warning for s-1: measured use was asked for" in repr(report.table())


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_check_warns_about_preschools(weather, detail):
    preschool = [{"category": "Samhällsfunktion", "detail": "Förskola"}]
    portfolio = Portfolio.from_stock(
        _schools("s-1", purposes=preschool), weather=weather, detail=detail
    )
    (warning,) = portfolio.check().rows[0]["warnings"]
    assert "this is a preschool" in warning
    assert f"Check: {warning}" in portfolio.assumptions["s-1"]


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_an_unlikely_heated_area_is_shown_and_can_be_replaced(weather, detail):
    records = _schools("s-1", "s-2")

    def area_warnings(portfolio):
        return [
            row["building"]
            for row in portfolio.check().rows
            if any("heated area" in text for text in row["warnings"])
        ]

    portfolio = Portfolio.from_stock(records, weather=weather, detail=detail)
    model_area = portfolio["s-1"].geometry.conditioned_floor_area_m2
    assert area_warnings(portfolio) == []
    wrong = Portfolio.from_stock(
        records,
        weather=weather,
        detail=detail,
        overrides={"s-1": {"atemp_m2": 0.07 * model_area}},
    )
    assert wrong["s-1"].load_reference_area_m2 == pytest.approx(0.07 * model_area)
    assert wrong["s-2"].load_reference_area_m2 == 90
    assert area_warnings(wrong) == ["s-1"]
    assert "0.07 times" in repr(wrong.check().table())


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_overrides_replace_the_record_for_one_building(weather, detail):
    portfolio = Portfolio.from_stock(
        _schools("s-1", "s-2"),
        weather=weather,
        detail=detail,
        heating="district_heat",
        overrides={"s-1": {"construction_year": 1990, "heating": "electric_direct"}},
    )
    assert portfolio["s-1"].construction_year == 1990
    assert portfolio["s-2"].construction_year == 1975
    carriers = [b.hvac.delivery.heating.carrier for b in portfolio]
    assert carriers == ["electric_direct", "district_heat"]
    assert any(
        "Given for this building in place of the record: construction_year 1990" in text
        for text in portfolio.assumptions["s-1"]
    )


def test_wrong_overrides_are_refused(weather):
    def build(**options):
        return Portfolio.from_stock(_schools("s-1"), weather=weather, **options)

    with pytest.raises(TypeError, match="can't set colour; choose from heating"):
        build(overrides={"s-1": {"colour": "red"}})
    with pytest.raises(TypeError, match="belongs to one building"):
        build(atemp_m2=900)
    with pytest.raises(ValueError, match="1 of 1 overrides") as error:
        build(labels={"s-1": "A"}, overrides={"secret-id": {"storeys": 2}})
    assert "secret-id" not in str(error.value)


def test_labels_for_a_larger_table_work_and_errors_show_no_identifier(weather):
    labels = {"s-1": "A", "s-2": "B", "s-3": "C"}
    portfolio = Portfolio.from_stock(
        _schools("s-1", "s-2"), weather=weather, labels=labels, groups=labels
    )
    assert [building.identifier for building in portfolio] == ["A", "B"]
    with pytest.raises(ValueError, match="1 of 2 labels.*1 of its 2") as error:
        Portfolio.from_stock(
            _schools("s-1", "s-2"), weather=weather, labels={"s-1": "A", "s-9": "B"}
        )
    assert "s-9" not in str(error.value) and "s-2" not in str(error.value)


def test_parallel_script_without_a_main_guard_says_what_to_do(tmp_path):
    script = tmp_path / "study.py"
    script.write_text(
        "import multiprocessing\n"
        "import epsm\n"
        "multiprocessing.set_start_method('spawn', force=True)\n"
        "sample = epsm.sample()\n"
        "epsm.Portfolio(sample.buildings[:2], weather=sample.weather)"
        ".evaluate([], workers=2)\n"
    )
    run = subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, timeout=300
    )
    assert run.returncode and 'under if __name__ == "__main__":' in run.stderr


def _courtyard_and_plain(weather):
    courtyard = box(0, 0, 40, 40).difference(box(12, 12, 28, 28))
    shape = dict(construction_year=1975, storeys=2, storey_height_m=3.0)
    return Portfolio.from_archetypes(
        [
            dict(footprint=courtyard, identifier="courtyard", **shape),
            dict(footprint=box(0, 0, 40, 20), identifier="plain", **shape),
        ],
        weather=weather,
        category="multi_family",
    )


def test_a_foundation_iso_13370_cannot_describe_runs_and_says_so(weather, tmp_path):
    portfolio = _courtyard_and_plain(weather)
    warnings = {row["building"]: row["warnings"] for row in portfolio.check().rows}
    assert "simplified model" in warnings["courtyard"][0]
    assert warnings["plain"] == ()
    results = portfolio.evaluate(["envelope"], directory=tmp_path / "runs")
    assert [row["status"] for row in results.rows] == ["complete"] * 4
    for row in results.rows:
        said = any("simplified model" in text for text in row["assumptions"])
        assert said == (row["building"] == "courtyard")
    alone = portfolio["courtyard"].simulate(weather=weather, directory=tmp_path / "one")
    assert "simplified model" in alone.diagnostics["engine_assumptions"][-1]


def test_chosen_ground_settings_are_never_replaced(weather, tmp_path):
    settings = resolve_engine_options("epsm_rc", {})[0]["settings"]
    building = _courtyard_and_plain(weather)["courtyard"]
    with pytest.raises(ValueError, match="cannot contain holes"):
        building.simulate(weather=weather, directory=tmp_path, settings=settings)


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_records_are_read_before_any_building_is_made(weather, detail, monkeypatch):
    open_connection = []

    class Stock:
        def iter_records(self):
            open_connection.append(True)
            yield from _schools("s-1", "s-2")
            open_connection.clear()

    from epsm import portfolio, record_assembly

    def made_while_connected(original):
        def make(*args, **options):
            assert not open_connection
            return original(*args, **options)

        return make

    monkeypatch.setattr(
        portfolio,
        "building_from_archetype",
        made_while_connected(portfolio.building_from_archetype),
    )
    monkeypatch.setattr(
        record_assembly.EPSMBuilding,
        "from_record",
        made_while_connected(record_assembly.EPSMBuilding.from_record),
    )
    assert len(Portfolio.from_stock(Stock(), weather=weather, detail=detail)) == 2
