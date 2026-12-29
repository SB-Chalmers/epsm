"""Schools can be built, and check() says what a researcher should look at first."""

import os
import subprocess
import sys
from dataclasses import replace
from datetime import date, timedelta
from importlib.resources import files

import pytest

pytest.importorskip("epsm_db")
from epsm_core import Weather
from epsm_data.swedish_calendar import school_days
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
    # The synthetic record is all homes; make its whole area a school.
    observations = tuple(
        {**row, "source_field": "EgenAtempSkolor"}
        if row["source_field"] == "EgenAtempBostad"
        else row
        for row in record.observations
    )
    return [
        replace(record, building_id=i, facts=facts, observations=observations)
        for i in identifiers
    ]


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


@pytest.mark.parametrize(
    "category,source",
    [("school", "closed on public holidays"), ("office", "weekdays spread evenly")],
)
def test_schools_and_offices_need_no_calendar(weather, tmp_path, category, source):
    portfolio = Portfolio.from_archetypes([_outline(category)], weather=weather)
    assert portfolio.check()
    (assumptions,) = portfolio.assumptions.values()
    assert any(source in text for text in assumptions)
    row = portfolio.evaluate([], directory=tmp_path).rows[0]
    assert row["status"] == "complete", row["missing"]


def test_active_dates_can_be_given(weather):
    days = school_days(weather.climate.calendar_year)
    assert len(days) == 179  # not Sveby's 220 days, and still allowed
    portfolio = Portfolio.from_archetypes(
        [_outline("school"), _outline("office"), _outline("multi_family")],
        weather=weather,
        active_dates=days,
    )
    for name in ("building-1", "building-2"):
        assert "In use on the 179 days given" in portfolio.assumptions[name]
        fraction = portfolio[name].operation.occupancy_fraction.annual_values
        in_use = sum(any(fraction[24 * n : 24 * n + 24]) for n in range(365))
        assert in_use == 179


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_active_dates_can_be_given_for_one_school_in_a_stock(weather, detail):
    days = school_days(weather.climate.calendar_year, sports_week=7)
    portfolio = Portfolio.from_stock(
        _schools("s-1", "s-2"),
        weather=weather,
        detail=detail,
        overrides={"s-1": {"active_dates": days}},
    )
    assert "In use on the 179 days given" in portfolio.assumptions["s-1"]
    assert "In use on the 179 days given" not in portfolio.assumptions["s-2"]
    assert not any(
        _day(
            portfolio["s-1"].operation.occupancy_fraction, days[-1] + timedelta(days=1)
        )
    )


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_schools_are_empty_on_holidays_in_normal_use(weather, detail):
    (school,) = Portfolio.from_stock(_schools("s-1"), weather=weather, detail=detail)
    year = weather.climate.calendar_year
    people = school.operation.occupancy_fraction
    for closed in (date(year, 12, 25), date(year, 12, 29), date(year, 7, 14)):
        assert not any(_day(people, closed))
    in_use = sum(
        any(_day(people, date(year, 1, 1) + timedelta(days=n))) for n in range(365)
    )
    assert in_use == 220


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
    assert "there are no measured values for schools" in repr(report.table())
    houses = [replace(_record("single_family", 1975), building_id="h-1")]
    measured = Portfolio.from_stock(
        houses, weather=weather, detail=detail, use="measured"
    )
    assert "Warning for h-1: measured use was asked for" in repr(
        measured.check().table()
    )


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_check_warns_about_preschools(weather, detail):
    preschool = [{"category": "Samhällsfunktion", "detail": "Förskola"}]
    portfolio = Portfolio.from_stock(
        _schools("s-1", purposes=preschool), weather=weather, detail=detail
    )
    (warning,) = portfolio.check().rows[0]["warnings"]
    assert "this is a preschool" in warning
    assert f"Check: {warning}" in portfolio.assumptions["s-1"]


def _day(schedule, day):
    first = (day - date(day.year, 1, 1)).days * 24
    return list(schedule.hourly(day.year)[first : first + 24])


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_schools_follow_the_school_day_with_measured_use(weather, detail):
    records = _schools("s-1", "s-2")
    normal = Portfolio.from_stock(records, weather=weather, detail=detail)["s-1"]
    portfolio = Portfolio.from_stock(
        records,
        weather=weather,
        detail=detail,
        use="measured",
        overrides={"s-2": {"preschool": True}},
    )
    school, preschool = portfolio
    year = weather.climate.calendar_year
    use = school.operation
    assert set(use.heating_setpoint.all_values) == {22}
    autumn_break = date(year, 11, 1)
    assert not any(_day(use.occupancy_fraction, autumn_break))
    assert set(_day(use.equipment_fraction, autumn_break)) == {0.37}
    assert len(set(_day(use.occupancy_fraction, date(year, 10, 4)))) > 4

    def electricity(building):
        use = building.operation
        return use.lighting_gain_w_m2 * sum(
            use.lighting_fraction.hourly(year)
        ) + use.equipment_gain_w_m2 * sum(use.equipment_fraction.hourly(year))

    assert electricity(school) == pytest.approx(electricity(normal))
    assert electricity(preschool) == pytest.approx(14_100)
    assert school._use == "measured"
    said = portfolio.assumptions
    assert "typical Swedish school calendar" in " ".join(said["s-1"])
    assert "typical Swedish preschool calendar" in " ".join(said["s-2"])


@pytest.mark.parametrize("detail", ["simple", "record"])
@pytest.mark.parametrize("use", ["normal", "measured"])
def test_the_heating_can_be_lowered_at_night_and_on_closed_days(weather, detail, use):
    portfolio = Portfolio.from_stock(
        _schools("s-1", "s-2", "s-3"),
        weather=weather,
        detail=detail,
        use=use,
        night_setpoint_c=19,
        overrides={
            "s-2": {"closed_setpoint_c": 17},
            "s-3": {"closed_setpoint_c": 17, "systems_run": "weekdays"},
        },
    )
    night_only, both, timer = (b.operation.heating_setpoint for b in portfolio)
    year = weather.climate.calendar_year
    evening = 17 if use == "normal" else 18
    open_day = [19] * 5 + [22] * (evening - 5) + [19] * (24 - evening)
    wednesday, christmas = date(year, 10, 4), date(year, 12, 25)
    sunday = date(year, 10, 8)
    for schedule in (night_only, both, timer):
        assert _day(schedule, wednesday) == open_day
    assert _day(night_only, christmas) == open_day
    assert set(_day(both, christmas)) == {17}
    assert _day(timer, christmas) == open_day
    assert set(_day(timer, sunday)) == {17}
    assert "19 °C at night" in " ".join(portfolio.assumptions["s-1"])
    assert "timer that runs every weekday" in " ".join(portfolio.assumptions["s-3"])


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_a_preschool_has_its_own_normal_use(weather, detail):
    portfolio = Portfolio.from_stock(
        _schools("s-1"), weather=weather, detail=detail, preschool=True
    )
    (building,) = portfolio
    assert building.operation.occupant_density_per_m2 == 0.067
    assert building._use == "normal"
    assert portfolio.check().rows[0]["warnings"] == ()


def test_school_options_leave_other_buildings_alone_and_are_checked(weather):
    options = dict(weather=weather, use="measured")
    outlines = [_outline("office"), _outline("multi_family")]
    given = Portfolio.from_archetypes(
        outlines, night_setpoint_c=16, preschool=True, systems_run="weekdays", **options
    )
    plain = Portfolio.from_archetypes(outlines, **options)
    assert [b.operation for b in given] == [b.operation for b in plain]
    with pytest.raises(ValueError, match="closed_setpoint_c.* from 5 to 22"):
        Portfolio.from_archetypes([_outline("school")], closed_setpoint_c=30, **options)
    with pytest.raises(ValueError, match="preschool is True or False"):
        Portfolio.from_stock(_schools("s-1"), preschool="yes", **options)
    with pytest.raises(ValueError, match="'school_days'.*'weekdays'"):
        Portfolio.from_stock(_schools("s-1"), systems_run="always", **options)


def test_lower_setpoints_reduce_the_heating(weather, tmp_path):
    portfolio = Portfolio.from_archetypes(
        [
            _outline("school", identifier="on"),
            _outline("school", identifier="night", night_setpoint_c=18),
            _outline(
                "school", identifier="both", night_setpoint_c=18, closed_setpoint_c=18
            ),
        ],
        weather=weather,
    )
    rows = portfolio.evaluate([], directory=tmp_path).rows
    heating = {row["building"]: row["heating_kwh_m2"] for row in rows}
    assert heating["both"] < heating["night"] < heating["on"]


@pytest.mark.parametrize("use", ["normal", "measured"])
def test_check_says_which_parts_have_a_generic_use(weather, use):
    (school,) = _schools("s-1")

    def with_areas(identifier, **shares):
        rows = [
            row
            for row in school.observations
            if row["source_field"] != "EgenAtempSkolor"
        ]
        (row,) = [
            row
            for row in school.observations
            if row["source_field"] == "EgenAtempSkolor"
        ]
        rows += [
            {**row, "source_field": f"EgenAtemp{field}", "raw_values": [str(share)]}
            for field, share in shares.items()
        ]
        return replace(school, building_id=identifier, observations=tuple(rows))

    records = [
        with_areas("hall", Bad=100),
        with_areas("mixed", Skolor=60, Bad=40),
        with_areas("school", Skolor=100),
    ]
    portfolio = Portfolio.from_stock(records, weather=weather, detail="record", use=use)
    said = {
        row["building"]: " ".join(row["warnings"]) for row in portfolio.check().rows
    }
    assert "no profile for bath (100% of the area)" in said["hall"]
    assert "primary or secondary school" not in said["hall"]
    assert "no profile for bath (40% of the area)" in said["mixed"]
    assert "primary or secondary school" in said["mixed"]
    assert "no profile" not in said["school"]
    assert "Check: EPSM has no profile for bath" in " ".join(
        portfolio.assumptions["hall"]
    )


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


def _plinth_and_plain(weather):
    shape = dict(footprint=box(0, 0, 40, 20), storeys=2, storey_height_m=3.0)
    portfolio = Portfolio.from_archetypes(
        [dict(identifier="plinth", **shape), dict(identifier="plain", **shape)],
        weather=weather,
        category="multi_family",
        construction_year=1975,
    )
    building = portfolio["plinth"]
    building.foundation = building.foundation.updated(wall_height_above_grade_m=0.3)
    return portfolio


def test_a_foundation_iso_13370_cannot_describe_runs_and_says_so(weather, tmp_path):
    portfolio = _plinth_and_plain(weather)
    warnings = {row["building"]: row["warnings"] for row in portfolio.check().rows}
    assert "simplified model" in warnings["plinth"][0]
    assert "plinth" in warnings["plinth"][0]
    assert warnings["plain"] == ()
    results = portfolio.evaluate(["envelope"], directory=tmp_path / "runs")
    # The envelope package's roof board has no price yet, so its rows may be incomplete.
    assert {row["status"] for row in results.rows} <= {"complete", "incomplete"}
    assert len(results.rows) == 4
    for row in results.rows:
        said = any("simplified model" in text for text in row["assumptions"])
        assert said == (row["building"] == "plinth")
    alone = portfolio["plinth"].simulate(weather=weather, directory=tmp_path / "one")
    assert "simplified model" in alone.diagnostics["engine_assumptions"][-1]


def test_chosen_ground_settings_are_never_replaced(weather, tmp_path):
    settings = resolve_engine_options("epsm_rc", {})[0]["settings"]
    building = _plinth_and_plain(weather)["plinth"]
    with pytest.raises(ValueError, match="plinth is not supported"):
        building.simulate(weather=weather, directory=tmp_path, settings=settings)


def _courtyards(weather):
    shape = dict(
        footprint=box(0, 0, 40, 40).difference(box(12, 12, 28, 28)),
        storeys=3,
        storey_height_m=3.0,
    )
    return Portfolio.from_archetypes(
        [
            dict(
                identifier="school 1930",
                category="school",
                construction_year=1930,
                **shape,
            ),
            dict(
                identifier="homes 1930",
                category="multi_family",
                construction_year=1930,
                **shape,
            ),
            dict(
                identifier="homes 1995",
                category="multi_family",
                construction_year=1995,
                **shape,
            ),
        ],
        weather=weather,
    )


def test_courtyard_buildings_have_no_ground_model_warning(weather):
    for row in _courtyards(weather).check().rows:
        assert not any("simplified model" in text for text in row["warnings"])


@pytest.mark.skipif(
    not os.environ.get("ENERGYPLUS_EXE"), reason="needs EnergyPlus 24.2"
)
def test_courtyard_buildings_agree_with_energyplus(weather, tmp_path):
    portfolio = _courtyards(weather)
    reduced = portfolio.evaluate([], directory=tmp_path / "rc").rows
    detailed = portfolio.evaluate(
        [], engine="energyplus", directory=tmp_path / "energyplus"
    ).rows
    assert len(reduced) == len(detailed) == 3
    for quick, full in zip(reduced, detailed, strict=True):
        assert quick["building"] == full["building"]
        assert quick["heating_kwh_m2"] == pytest.approx(
            full["heating_kwh_m2"], rel=0.05
        )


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
