# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""Portfolio, packages, evaluate() and its results, with actual RC runs."""

import csv
import json
import os
from importlib.resources import files
from pathlib import Path

import pytest

pytest.importorskip("epsm_rc")
from epsm_core import Weather
from shapely.geometry import box

import epsm
from epsm import Portfolio, RenovationPackage, StagedPackage
from epsm.portfolio_results import COLUMNS, PortfolioResults

FACTORS = {"district_heat": 0.056, "electricity": 0.037}
PRICES = {"district_heat": 1.1, "electricity": 1.8}


@pytest.fixture(scope="module")
def weather():
    return Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")


def _items():
    return [
        dict(
            footprint=box(0, 0, 12, 9),
            category="single_family",
            construction_year=1975,
            storeys=2,
            storey_height_m=2.7,
            identifier="house",
        ),
        dict(
            footprint=box(0, 0, 30, 12),
            category="multi_family",
            construction_year=1955,
            storeys=3,
            storey_height_m=2.8,
            identifier="block",
        ),
    ]


@pytest.fixture(scope="module")
def portfolio(weather):
    return Portfolio.from_archetypes(_items(), weather=weather)


@pytest.fixture(scope="module")
def packages():
    envelope = RenovationPackage.standard("envelope")
    heat_pump = RenovationPackage.standard("heat_pump")
    staged = StagedPackage(
        "Envelope, then heat pump", [(2027, envelope), (2035, heat_pump)]
    )
    return envelope, heat_pump, staged


@pytest.fixture(scope="module")
def results(portfolio, packages, tmp_path_factory):
    return portfolio.evaluate(
        packages,
        engine="rc",
        period=(2027, 2076),
        factors=FACTORS,
        prices=PRICES,
        directory=tmp_path_factory.mktemp("runs"),
    )


def test_packages_validate_and_suggest_the_next_step():
    package = RenovationPackage("Walls", ["insulate_wall.stone_wool_100"])
    assert "try building.evaluate" in repr(package)
    assert RenovationPackage.standard("envelope").measures[1] == (
        "insulate_roof.attic_loose_glass_wool_200",
        "insulate_roof.roof_stone_wool_board_150",
    )
    with pytest.raises(ValueError, match="at least one measure"):
        RenovationPackage("Empty", [])
    with pytest.raises(ValueError, match="repeat"):
        RenovationPackage("Twice", ["a.b", "a.b"])
    with pytest.raises(ValueError, match="choose one of"):
        RenovationPackage.standard("everything")
    with pytest.raises(ValueError, match="must increase"):
        StagedPackage("Backwards", [(2035, package), (2027, package)])
    with pytest.raises(ValueError, match="whole calendar year"):
        StagedPackage("Offset", [(8.5, package)])
    staged = StagedPackage("Later", [(2030, package)])
    assert staged.years == (2030,) and "2030: Walls" in repr(staged)


def test_unknown_measure_is_refused_before_any_simulation(portfolio, tmp_path):
    typo = RenovationPackage("Typo", ["insulate_wall.stone_wool_1000"])
    with pytest.raises(ValueError, match="did you mean insulate_wall.stone_wool_100"):
        portfolio.evaluate([typo], directory=tmp_path)
    assert not list(tmp_path.iterdir())


def test_portfolio_from_archetypes_is_ready_and_states_its_assumptions(portfolio):
    assert len(portfolio) == 2 and portfolio["house"].identifier == "house"
    assert "try .check()" in repr(portfolio)
    for engine in ("rc", "energyplus"):
        report = portfolio.check(engine=engine)
        assert report.ready and "next: portfolio.evaluate" in repr(report)
    notes = portfolio.assumptions["block"]
    assert any("Atemp" in note for note in notes)
    assert any("Window share" in note for note in notes)
    assert any("district heat" in note for note in notes)
    assert portfolio["block"].load_reference_area_m2 == pytest.approx(
        0.88 * 30 * 12 * 3
    )


def test_portfolio_from_authored_buildings_and_its_checks(weather, portfolio):
    draft = epsm.Building(identifier="draft")
    mixed = Portfolio(
        [portfolio["house"], draft],
        weather=weather,
        assumptions={"draft": ["An empty draft"]},
    )
    report = mixed.check()
    assert not report.ready and "see .table()" in repr(report)
    assert report.table()[1]["ready"] == "no" and report.table()[1]["to_fix"]
    assert mixed.assumptions["draft"] == ("An empty draft",)
    with pytest.raises(ValueError, match="unique"):
        Portfolio([portfolio["house"], portfolio["house"]], weather=weather)
    with pytest.raises(TypeError, match="epsm.Building"):
        Portfolio(["house"], weather=weather)
    assert not draft.check(engine="rc")


def test_portfolio_from_stock_records_and_skipped_records(weather):
    db = pytest.importorskip("epsm_db")
    from datetime import date

    from epsm_db.enums import BuildingType

    def record(identifier, facts, storeys="3", atemp="950"):
        return db.BuildingRecord(
            "source",
            identifier,
            BuildingType.RESIDENTIAL_MULTIFAMILY,
            box(0, 0, 30, 12),
            facts,
            certificates=(
                {
                    "certificate_id": "c",
                    "certificate_date": date(2024, 1, 1),
                    "date_status": "verified",
                    "subject_count": 1,
                    "loaded_building_count": 1,
                    "matching_status": "fully_matched",
                },
            ),
            observations=tuple(
                {
                    "certificate_id": "c",
                    "source_field": name,
                    "raw_values": [value],
                    "mapping_status": "verified",
                }
                for name, value in (("EgenAntalPlan", storeys), ("EgenAtemp", atemp))
            ),
        )

    stock = [record("r1", {"construction_year": 1962}), record("r2", {})]
    built = Portfolio.from_stock(stock, weather=weather)
    assert [b.identifier for b in built] == ["r1"]
    assert built.skipped == (
        {
            "building": "r2",
            "reason": "the record has no construction year; detail='record' reads "
            "more of the record and may build it",
        },
    )
    assert "1 records skipped" in repr(built)
    assert built["r1"].load_reference_area_m2 == 950
    assert any("Storey height 3 m assumed" in note for note in built.assumptions["r1"])
    assert built.check().ready


def test_evaluate_gives_baseline_then_one_row_per_package_and_stage(results, packages):
    assert results.buildings == ("house", "block")
    assert results.packages == tuple(package.name for package in packages)
    rows = results.filter(building="block").rows
    assert [(r["package"], r["stage"], r["year"]) for r in rows] == [
        ("Baseline", 0, 2027),
        ("Envelope", 1, 2027),
        ("Heat pump", 1, 2027),
        ("Envelope, then heat pump", 1, 2027),
        ("Envelope, then heat pump", 2, 2035),
    ]
    baseline, envelope, heat_pump, stage_1, stage_2 = rows
    assert baseline["status"] == "complete"
    assert envelope["delivered_kwh"] < baseline["delivered_kwh"]
    assert envelope["energy_saving_kwh"] == pytest.approx(
        baseline["delivered_kwh"] - envelope["delivered_kwh"]
    )
    # The staged package's first stage is the same state as the envelope package.
    assert stage_1["delivered_kwh"] == envelope["delivered_kwh"]
    assert stage_2["delivered_kwh"] < heat_pump["delivered_kwh"]
    assert set(heat_pump["delivered_by_carrier"]) == {"electricity"}
    assert "PortfolioResults(2 buildings × 3 packages, 10 rows" in repr(results)


def test_baseline_carbon_and_cost_follow_from_energy_by_hand(results):
    baseline = results.filter(building="block", package="Baseline")[0]
    heat = baseline["delivered_by_carrier"]["district_heat"]
    assert baseline["carbon_b6_kgco2e"] == pytest.approx(heat * 0.056 * 50)
    # the baseline also replaces the windows and equipment it keeps
    assert baseline["carbon_total_kgco2e"] == pytest.approx(
        heat * 0.056 * 50 + baseline["carbon_b4_kgco2e"]
    )
    assert baseline["energy_cost_per_year"] == pytest.approx(heat * 1.1)
    # Year-end payments discounted at the default 3 % real rate.
    annuity = sum(1.03**-year for year in range(1, 51))
    assert baseline["energy_present_value"] == pytest.approx(heat * 1.1 * annuity)
    assert baseline["global_cost"] == pytest.approx(
        heat * 1.1 * annuity
        + baseline["replacement_present_value"]
        - baseline["residual_value"]
    )
    assert baseline["investment_present_value"] == 0
    assert baseline["delivered_kwh_m2"] == pytest.approx(
        heat / baseline["reference_area_m2"]
    )


def test_staged_energy_carbon_uses_each_state_from_its_year(results):
    baseline, _, _, stage_1, stage_2 = results.filter(building="block").rows
    after = stage_2["delivered_by_carrier"]["electricity"]
    expected = (
        stage_1["delivered_by_carrier"]["district_heat"] * 0.056 * 8
        + after * 0.037 * 42
    )
    assert stage_2["carbon_b6_kgco2e"] == pytest.approx(expected, rel=1e-6)


def test_roof_step_fits_a_flat_roof_or_is_marked_not_applicable(results):
    envelope = results.filter(building="block", package="Envelope")[0]
    skipped = any(
        note.startswith("insulate_roof.attic_loose_glass_wool_200")
        for note in envelope["not_applicable"]
    )
    # The block has a flat roof: the roof board goes on it (epsm_data#225). A Data
    # release from before that fix skips the step and says so.
    assert skipped != (
        "insulate_roof.roof_stone_wool_board_150" in envelope["measures"]
    )
    assert "insulate_wall.stone_wool_100" in envelope["measures"]
    assert "seal_envelope.renovated_joints" in envelope["measures"]


def test_package_with_no_fitting_measure_gets_a_not_applicable_row(portfolio, tmp_path):
    attic = RenovationPackage(
        "Attic only", ["insulate_roof.attic_loose_glass_wool_200"]
    )
    rows = portfolio.evaluate([attic], factors=FACTORS, directory=tmp_path).rows
    row = next(
        r for r in rows if r["package"] == "Attic only" and r["building"] == "house"
    )
    assert row["status"] == "not applicable" and row["delivered_kwh"] is None
    assert row["carbon_total_kgco2e"] is None and row["not_applicable"]


def test_every_row_carries_coverage_assumptions_and_provenance(results):
    ids = set()
    for row in results:
        assert set(row["coverage"]) == {
            "energy",
            "carbon_a1_a5",
            "carbon_b4",
            "carbon_b6",
            "carbon_c",
            "investment",
            "energy_cost",
            "replacement_cost",
        }
        assert any("rc" in note.lower() for note in row["assumptions"])
        assert any("Atemp" in note for note in row["assumptions"])
        assert len(row["provenance_id"]) == 16
        ids.add(row["provenance_id"])
        assert row["energy_boundary"] == "space_heating_and_fans"
    assert len(ids) == len(results)


def test_missing_values_are_none_with_a_reason_never_zero(results):
    # Which parts the catalogue can price or assess changes as Data fills gaps, so
    # the rule is checked on whatever is incomplete today.
    parts = {
        "carbon_a1_a5": "carbon_a1_a5_kgco2e",
        "carbon_b6": "carbon_b6_kgco2e",
        "investment": "investment",
    }
    for row in results:
        gaps = [
            part for part, state in row["coverage"].items() if state == "incomplete"
        ]
        assert (row["status"] == "incomplete") == bool(gaps)
        if gaps:
            assert row["missing"]
        for part, column in parts.items():
            if part in gaps:
                assert row[column] is None
        if set(gaps) & {"carbon_a1_a5", "carbon_b4", "carbon_b6", "carbon_c"}:
            assert row["carbon_total_kgco2e"] is None
        if set(gaps) & {"investment", "energy_cost", "replacement_cost"}:
            assert row["global_cost"] is None
        assert row["delivered_kwh"] > 0  # what is known stays visible


def test_without_factors_or_prices_energy_carbon_and_cost_stay_incomplete(
    portfolio, packages, tmp_path, monkeypatch
):
    from epsm import evaluate as module

    monkeypatch.setattr(module, "_scenarios", lambda: None)
    rows = (
        Portfolio([portfolio["house"]], weather=portfolio.weather)
        .evaluate([packages[0]], directory=tmp_path)
        .rows
    )
    assert (
        rows[0]["carbon_b6_kgco2e"] is None
        and rows[0]["coverage"]["carbon_b6"] == "incomplete"
    )
    assert rows[0]["energy_cost_per_year"] is None
    assert any("pass factors=" in reason for reason in rows[0]["missing"])
    assert rows[0]["delivered_kwh"] > 0


def test_assessment_choices_reach_the_lca_settings(portfolio, packages, tmp_path):
    rows = (
        portfolio["block"]
        .evaluate(
            [packages[0]],
            weather=portfolio.weather,
            factors=FACTORS,
            directory=tmp_path,
            assessment={"material_modules": ("A1A3", "A4", "A5.1")},
        )
        .rows
    )
    envelope = rows[1]
    assert (
        envelope["coverage"]["carbon_c"] == "excluded"
        and envelope["carbon_c_kgco2e"] is None
    )
    assert envelope["carbon_total_kgco2e"] == pytest.approx(
        envelope["carbon_a1_a5_kgco2e"]
        + envelope["carbon_b4_kgco2e"]
        + envelope["carbon_b6_kgco2e"]
    )
    assert envelope["carbon_saving_kgco2e"] > 0 and envelope["carbon_payback_years"] > 0


def test_evaluate_rejects_bad_requests_before_running(portfolio, packages, tmp_path):
    envelope, _, staged = packages
    with pytest.raises(ValueError, match="outside the period"):
        portfolio.evaluate([staged], period=(2028, 2060), directory=tmp_path)
    with pytest.raises(ValueError, match="outside the period 2027-2031"):
        portfolio.evaluate([staged], period=5, directory=tmp_path)
    with pytest.raises(ValueError, match="unique"):
        portfolio.evaluate([envelope, envelope], directory=tmp_path)
    with pytest.raises(ValueError, match="engine must be"):
        portfolio.evaluate([envelope], engine="trnsys", directory=tmp_path)
    with pytest.raises(TypeError, match="RenovationPackage"):
        portfolio.evaluate([3], directory=tmp_path)
    assert not list(tmp_path.iterdir())


def test_a_building_that_is_not_ready_does_not_stop_the_others(
    weather, portfolio, packages, tmp_path
):
    mixed = Portfolio(
        [epsm.Building(identifier="draft"), portfolio["house"]], weather=weather
    )
    out = mixed.evaluate([packages[0]], factors=FACTORS, directory=tmp_path)
    draft = out.filter(building="draft").rows
    assert {row["status"] for row in draft} == {"not ready"}
    assert draft[0]["missing"] and draft[0]["delivered_kwh"] is None
    assert out.filter(building="house")[0]["delivered_kwh"] > 0


def test_a_period_in_years_is_the_default_period(
    portfolio, packages, results, tmp_path
):
    import inspect

    from epsm.evaluate import DEFAULT_PERIOD, evaluate

    assert DEFAULT_PERIOD == (2027, 2076)
    for function in (evaluate, Portfolio.evaluate):
        assert (
            inspect.signature(function).parameters["period"].default == DEFAULT_PERIOD
        )
    counted = portfolio.evaluate(
        packages, period=50, factors=FACTORS, prices=PRICES, directory=tmp_path
    )
    for mine, theirs in zip(counted, results, strict=True):
        for name in theirs:
            if isinstance(theirs[name], (int, float)) or name in (
                "coverage",
                "missing",
            ):
                assert mine[name] == theirs[name], (theirs["package"], name)
    totals = [
        row["carbon_total_kgco2e"] for row in counted if row["status"] == "complete"
    ]
    assert totals and all(value is not None for value in totals)


def test_workers_give_the_same_rows(portfolio, packages, results, tmp_path):
    parallel = portfolio.evaluate(
        packages, workers=2, factors=FACTORS, prices=PRICES, directory=tmp_path
    )
    for mine, theirs in zip(parallel, results):
        for name in ("building", "package", "stage", "status", "coverage", "missing"):
            assert mine[name] == theirs[name]
        assert mine["delivered_kwh"] == pytest.approx(theirs["delivered_kwh"])


@pytest.fixture(scope="module")
def gapped(results):
    """The results with one known gap, so the checks do not depend on Data's gaps."""
    rows = [dict(row) for row in results.rows]
    for row in rows:
        if row["package"] == "Heat pump":
            row.update(
                status="incomplete",
                carbon_a1_a5_kgco2e=None,
                carbon_total_kgco2e=None,
                coverage=dict(row["coverage"], carbon_a1_a5="incomplete"),
                missing=("heat_pump.air_water_unit: factor A1A3 is missing",),
            )
    return PortfolioResults(rows, settings=results.settings)


def test_tables_show_missing_as_a_dash(gapped):
    results = gapped
    table = results.table()
    assert table.columns[:3] == ("building", "package", "stage_name")
    text = repr(table)
    assert "Envelope, then heat pump" in text and "–" in text
    assert "<table>" in table._repr_html_()
    trust = results.filter(package="Heat pump").table("trust")
    assert trust[1]["missing"] and isinstance(trust[1]["assumptions"], tuple)
    assert tuple(results.table("all").columns) == tuple(COLUMNS)
    with pytest.raises(ValueError, match="view is one of"):
        results.table("everything")


def test_export_writes_csv_excel_and_json_without_overwriting(gapped, tmp_path):
    results = gapped
    path = results.export(tmp_path / "results.csv")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(results) and list(rows[0]) == list(COLUMNS)
    heat_pump = next(r for r in rows if r["package"] == "Heat pump")
    assert (
        heat_pump["carbon_total_kgco2e"] == ""
        and heat_pump["coverage_carbon_a1_a5"] == "incomplete"
    )
    with pytest.raises(FileExistsError):
        results.export(path)
    assert results.export(path, overwrite=True) == path
    saved = json.loads(
        results.export(tmp_path / "results.json").read_text(encoding="utf-8")
    )
    assert saved["format"] == "epsm-portfolio-results-1" and len(saved["rows"]) == len(
        results
    )
    with pytest.raises(ValueError, match="must end in"):
        results.export(tmp_path / "results.txt")
    with pytest.raises(FileNotFoundError):
        results.export(tmp_path / "missing" / "results.csv")
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.load_workbook(results.export(tmp_path / "results.xlsx"))
    assert book.sheetnames == ["results", "columns", "settings"]
    assert book["results"].max_row == len(results) + 1
    assert not [p for p in tmp_path.iterdir() if p.suffix == ".part"]


def test_to_dataframe_has_every_column(gapped):
    results = gapped
    pandas = pytest.importorskip("pandas")
    frame = results.to_dataframe()
    assert list(frame.columns) == list(COLUMNS) and len(frame) == len(results)
    assert pandas.isna(
        frame.loc[frame["package"] == "Heat pump", "carbon_total_kgco2e"]
    ).all()


def test_plots_return_a_figure_and_leave_global_settings_alone(results):
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    before = dict(matplotlib.rcParams)
    for kind in ("carbon", "cost", "energy"):
        figure = results.plot(kind)
        assert len(figure.axes) == 2 and figure.axes[0].get_ylabel()
    assert dict(matplotlib.rcParams) == before
    from matplotlib import pyplot

    own, axis = pyplot.subplots()
    assert results.filter(building="house").plot("energy", ax=axis) is own
    with pytest.raises(ValueError, match="one building"):
        results.plot("energy", ax=axis)
    with pytest.raises(ValueError, match="kind is one of"):
        results.plot("comfort")
    pyplot.close(own)


def test_empty_results_and_the_top_level_stay_small():
    assert (
        repr(PortfolioResults([]))
        == "PortfolioResults(0 rows; evaluate a Portfolio to fill it)"
    )
    for name in (
        "Building",
        "Portfolio",
        "RenovationPackage",
        "StagedPackage",
        "sample",
    ):
        assert name in epsm.__all__


@pytest.mark.skipif(
    not os.environ.get("ENERGYPLUS_EXE"), reason="needs EnergyPlus 24.2"
)
def test_evaluate_runs_with_energyplus(portfolio, packages, tmp_path):
    rows = (
        portfolio["house"]
        .evaluate(
            [packages[2]],
            weather=portfolio.weather,
            engine="energyplus",
            factors=FACTORS,
            prices=PRICES,
            directory=tmp_path,
        )
        .rows
    )
    assert all("one-year Kiva ground" in row["limits"] for row in rows)
    assert [row["engine"] for row in rows] == ["energyplus"] * 3
    assert (
        rows[0]["status"] == "complete"
        and rows[2]["delivered_kwh"] < rows[0]["delivered_kwh"]
    )
    assert any("EnergyPlus" in note for note in rows[0]["assumptions"])


def test_cost_parts_add_up_to_the_global_cost_and_zero_rate_is_undiscounted(
    portfolio, packages, tmp_path
):
    one = Portfolio([portfolio["block"]], weather=portfolio.weather)
    rows = one.evaluate(
        [packages[0]], factors=FACTORS, prices=PRICES, directory=tmp_path / "a"
    ).rows
    for row in rows:
        if row["global_cost"] is not None:
            parts = (
                row["investment_present_value"]
                + row["energy_present_value"]
                + row["replacement_present_value"]
                - row["residual_value"]
            )
            assert row["global_cost"] == pytest.approx(parts)
    flat = one.evaluate(
        [packages[0]],
        factors=FACTORS,
        prices=PRICES,
        discount_rate=0,
        directory=tmp_path / "b",
    ).rows[0]
    assert flat["global_cost"] == pytest.approx(
        flat["energy_cost_per_year"] * 50
        + flat["replacement_present_value"]
        - flat["residual_value"]
    )
    assert rows[0]["global_cost"] < flat["global_cost"]


def test_cost_plot_stacks_its_parts(results):
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    figure = results.plot("cost")
    labels = {
        text.get_text() for legend in figure.legends for text in legend.get_texts()
    }
    assert "Energy" in labels


def test_table_marks_cells_cut_to_the_column_width():
    from epsm.portfolio_results import Table

    text = repr(
        Table([{"coverage": "incomplete: " + "carbon_a1_a5, " * 5}], ["coverage"])
    )
    cell = text.splitlines()[2]
    assert len(cell) == 40 and cell.endswith("…")


def test_stock_records_can_become_detailed_record_models(weather, tmp_path):
    pytest.importorskip("epsm_db")
    from dataclasses import replace

    from test_record_building import _record

    records = [
        replace(_record("multi_family", 1977, storeys=3), building_id="flat"),
        replace(
            _record("multi_family", 1977, pitched=True, storeys=2), building_id="attic"
        ),
        replace(_record("multi_family", 1977), building_id="broken", geometry=None),
    ]
    built = Portfolio.from_stock(
        records, weather=weather, detail="record", heating="district_heat"
    )
    assert [b.identifier for b in built] == ["flat", "attic"]
    assert built.skipped[0]["building"] == "broken" and built.skipped[0]["reason"]
    notes = built.assumptions["flat"]
    assert notes[0].startswith("Geometry and systems: record model of flat")
    assert any(note.startswith("Fan power") for note in notes)
    assert built.check().ready
    rows = built.evaluate(
        [RenovationPackage.standard("envelope")], factors=FACTORS, directory=tmp_path
    ).rows
    assert rows[0]["status"] == "complete"
    assert rows[1]["delivered_kwh"] < rows[0]["delivered_kwh"]
    assert set(rows[0]["delivered_by_carrier"]) == {"district_heat", "electricity"}
    with pytest.raises(ValueError, match="detail is 'simple' or 'record'"):
        Portfolio.from_stock(records, weather=weather, detail="full")


def test_cost_estimates_are_moved_to_one_price_year(
    portfolio, packages, results, tmp_path
):
    pytest.importorskip("epsm_data.lifecycle")
    latest = results.settings["price_year"]
    assert isinstance(latest, int)
    note = f"Cost estimates moved to {latest} prices"
    assert all(any(n.startswith(note) for n in row["assumptions"]) for row in results)
    one = Portfolio([portfolio["block"]], weather=portfolio.weather)
    earlier = one.evaluate(
        [packages[0]],
        factors=FACTORS,
        prices=PRICES,
        price_year=2015,
        directory=tmp_path,
    )
    assert earlier.settings["price_year"] == 2015
    now = results.filter(building="block", package="Envelope")[0]
    then = earlier.filter(package="Envelope")[0]
    if now["investment"] is not None:
        assert then["investment"] < now["investment"]
    assert then["energy_cost_per_year"] == pytest.approx(now["energy_cost_per_year"])
    for bad in (1900, latest + 1, 2020.5, True):
        with pytest.raises(ValueError, match="price_year"):
            one.evaluate([packages[0]], price_year=bad, directory=tmp_path)


def test_stages_count_the_existing_equipment_they_take_out(
    portfolio, packages, results, tmp_path, monkeypatch
):
    pytest.importorskip("epsm_core.measures").with_existing_equipment
    _, _, _, stage_1, stage_2 = results.filter(building="block").rows
    assert stage_2["coverage"]["carbon_c"] == "covered"
    # the heat-pump stage removes the district-heating substation
    assert stage_2["carbon_c_kgco2e"] > stage_1["carbon_c_kgco2e"]
    assert not any("No heat generator" in n for n in stage_2["assumptions"])

    # without a design temperature the generator cannot be sized, and the rows say so
    monkeypatch.setattr(
        "epsm.evaluate.design_temperature_from_weather", lambda weather: None
    )
    one = Portfolio([portfolio["block"]], weather=portfolio.weather)
    rows = one.evaluate(
        [packages[0]], factors=FACTORS, prices=PRICES, directory=tmp_path
    ).rows
    assert all(
        any(n.startswith("No heat generator recorded") for n in row["assumptions"])
        for row in rows
    )
    assert rows[0]["delivered_kwh_m2"] == pytest.approx(
        results.filter(building="block")[0]["delivered_kwh_m2"]
    )


def test_baselines_replace_what_they_keep_and_stages_pay_for_removal(
    portfolio, packages, results, tmp_path
):
    model = pytest.importorskip("epsm_data.renovation").load_cost_model()
    if not getattr(model, "existing_equipment", None):
        pytest.skip("Data's cost model has no existing equipment yet")
    baseline, envelope, heat_pump, stage_1, stage_2 = results.filter(
        building="block"
    ).rows
    # 1955 block: windows (40 years) and the substation (25 years) fall due again
    assert baseline["carbon_b4_kgco2e"] > 0
    assert baseline["replacement_present_value"] > 0
    assert baseline["coverage"]["replacement_cost"] == "covered"
    assert any("replaced like for like" in n for n in baseline["assumptions"])
    # the heat-pump stage pays for taking the substation out
    found = portfolio["block"]
    one = Portfolio([found], weather=portfolio.weather)
    plain = one.evaluate(
        [packages[1]],
        factors=FACTORS,
        prices=PRICES,
        replacements=False,
        directory=tmp_path / "a",
    ).rows[1]
    assert plain["carbon_b4_kgco2e"] is None
    assert not any("replaced like for like" in n for n in plain["assumptions"])
    assert any("Taking out" in n for n in plain["assumptions"])
    assert any("Taking out" in n for n in heat_pump["assumptions"])
    # a building without a construction year says why nothing is replaced
    undated = found.copy()
    undated.construction_year = None
    row = (
        Portfolio([undated], weather=portfolio.weather)
        .evaluate([], factors=FACTORS, prices=PRICES, directory=tmp_path / "b")
        .rows[0]
    )
    assert row["carbon_b4_kgco2e"] == 0
    assert any("no construction year" in n for n in row["assumptions"])


def test_rows_and_tables_name_their_known_limits(results):
    from epsm.portfolio_results import LIMITS

    baseline, _, heat_pump, _, stage_2 = results.filter(building="block").rows
    assert set(results.limits) <= set(LIMITS)
    for row in results:
        assert set(row["limits"]) <= set(LIMITS)
        assert "one-year Kiva ground" not in row["limits"]  # an RC run
    # only the pathways with a heat pump use its proxy climate factor
    assert "proxy climate factors" not in baseline["limits"]
    assert "proxy climate factors" in heat_pump["limits"]
    assert "proxy climate factors" in stage_2["limits"]
    model = pytest.importorskip("epsm_data.renovation").load_cost_model()
    if model.fitted_to is None and stage_2["investment"]:
        assert "uncalibrated costs" in stage_2["limits"]
    summary = results.table()
    assert "limits" in summary.columns and "limits" in results.table("trust").columns
    text = repr(summary)
    assert "Known limits (see docs/validation.md):" in text
    assert "proxy climate factors: " in text
    assert "docs/validation.md" in summary._repr_html_()
    assert "proxy climate factors" in repr(results)
    # a view shows only the limits that concern it
    assert "uncalibrated costs" not in repr(results.table("carbon"))
    assert "proxy climate factors" not in repr(results.table("cost"))
    assert not any("Known limits" in note for note in results.table("energy").notes)
    assert "limits" in results.to_dataframe().columns


def test_rows_on_a_public_fallback_factor_say_so_until_the_epd_is_fetched(
    portfolio, tmp_path
):
    from types import SimpleNamespace

    from epsm.evaluate import _catalogues, _fallback_sources

    def reference(name):
        return SimpleNamespace(identifier="EPD-1", method="EN 15804", name=name)

    def renovations(name):
        return [SimpleNamespace(products=[SimpleNamespace(carbon_reference=None)])], {
            "carbon_references": {"EPD-1": reference(name)}
        }

    candidates, references = renovations("Glass wool (public fallback value)")
    assert _fallback_sources(SimpleNamespace(**references), candidates) == {
        "EPD-1 | EN 15804 | "
    }
    candidates, references = renovations("Glass wool, product EPD")
    assert _fallback_sources(SimpleNamespace(**references), candidates) == set()

    catalogue, real = _catalogues()
    fittings = real.get("reduce_dhw.low_flow_fittings").products[0].carbon_reference
    on_fallback = "fallback" in fittings.name.lower()
    rows = (
        Portfolio([portfolio["block"]], weather=portfolio.weather)
        .evaluate(
            [RenovationPackage("Fittings", ["reduce_dhw.low_flow_fittings"])],
            factors=FACTORS,
            prices=PRICES,
            directory=tmp_path,
        )
        .rows
    )
    assert "fallback climate factors" not in rows[0]["limits"]
    assert ("fallback climate factors" in rows[1]["limits"]) == on_fallback


def test_common_first_mistakes_say_how_to_fix_them(portfolio):
    import epsm

    assert "epsm.sample()" in epsm.__doc__ and "portfolio.evaluate" in epsm.__doc__
    with pytest.raises(TypeError, match=r"needs weather.*epsm\.sample\(\)\.weather"):
        Portfolio(portfolio.buildings)
    with pytest.raises(ValueError, match="choose one of deep, envelope"):
        portfolio.evaluate(["envelop"])
    with pytest.raises(ValueError, match="choose one of deep, envelope"):
        RenovationPackage.standard("nope")


def test_every_entry_point_takes_the_same_engine_names(portfolio, weather):
    from epsm._engines import engine_name
    from epsm.provenance import evaluation_identity
    from epsm.requirements import preflight

    assert [engine_name(n) for n in ("rc", "epsm_rc", "energyplus")] == [
        "epsm_rc",
        "epsm_rc",
        "energyplus",
    ]
    with pytest.raises(ValueError, match="must be 'rc' or 'energyplus', not 'eplus'"):
        engine_name("eplus")
    building = portfolio.buildings[0]
    assert building.check("rc").ready == building.check("epsm_rc").ready
    with pytest.raises(ValueError, match="'rc' or 'energyplus'"):
        building.simulate(engine="foo", weather=weather)
    with pytest.raises(ValueError, match="'rc' or 'energyplus'"):
        evaluation_identity(engine="foo", weather=weather)
    report = preflight(building, engine="rc", weather=weather)
    assert not any(d["code"] == "unsupported_engine" for d in report["diagnostics"])


def test_archetype_buildings_say_where_their_ventilation_comes_from():
    from epsm_core import Footprint

    from epsm.portfolio import building_from_archetype

    common = dict(
        footprint=Footprint.rectangle(30, 12),
        category="multi_family",
        construction_year=1990,
        storeys=3,
        storey_height_m=2.8,
    )
    _, notes = building_from_archetype(**common)
    assert "Ventilation F: the archetype's era default" in "\n".join(notes)
    _, notes = building_from_archetype(**common, ventilation="FTX")
    text = next(note for note in notes if note.startswith("Ventilation FTX"))
    assert "as given" in text and "heat recovery 0.6" in text
    assert "EPSM assumption for older units" in text


def _actual_year(source, folder, year):
    """The bundled weather relabelled as an actual-year file, 29 February included."""
    from datetime import date, timedelta

    lines = source.path.read_text(encoding="utf-8").splitlines()
    hours = {}
    for line in lines[8:]:
        fields = line.split(",")
        hours[tuple(map(int, fields[1:4]))] = fields
    header = lines[:7]
    header[4] = header[4].replace(",No,", ",Yes,") if year % 4 == 0 else header[4]
    day = date(year, 1, 1)
    header.append(f"DATA PERIODS,1,1,Data,{day:%A},1/1/{year},12/31/{year}")
    while day.year == year:
        source_day = 28 if (day.month, day.day) == (2, 29) else day.day
        for hour in range(1, 25):
            values = hours[day.month, source_day, hour][4:]
            stamp = [str(year), str(day.month), str(day.day), str(hour)]
            header.append(",".join(stamp + values))
        day += timedelta(1)
    path = folder / f"actual-{year}.epw"
    path.write_text("\n".join(header) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("year", [2022, 2024])
def test_record_models_follow_the_year_of_actual_weather(weather, tmp_path, year):
    pytest.importorskip("epsm_db")
    from dataclasses import replace

    from test_record_building import _record

    record = replace(_record("multi_family", 1977, storeys=3), building_id="flat")
    built = Portfolio.from_stock(
        [record],
        weather=_actual_year(weather, tmp_path, year),
        detail="record",
        heating="district_heat",
    )
    assert built.weather.calendar_year == year and built.check().ready
    row = built.evaluate([], factors=FACTORS, directory=tmp_path / "runs").rows[0]
    assert row["status"] == "complete", row["missing"]


def test_buildings_for_another_weather_year_are_not_ready(portfolio, tmp_path):
    built_for = portfolio.weather.calendar_year
    actual = _actual_year(portfolio.weather, tmp_path, 2024)
    other = Portfolio([portfolio["house"]], weather=actual)
    report = other.check()
    assert not report.ready
    reason = f"operating schedules for {built_for} with weather for 2024"
    assert reason in report.table()[0]["to_fix"][0]
    assert not portfolio["house"].check(weather=actual)
    assert portfolio["house"].check(weather=portfolio.weather)
    row = other.evaluate([], directory=tmp_path / "runs").rows[0]
    assert row["status"] == "not ready" and reason in row["missing"][0]


def test_an_authored_measure_keeps_its_service_life(portfolio, tmp_path):
    from epsm_core.measures import resolve_candidate
    from epsm_data import Catalogue, RenovationCatalogue, RenovationMeasure
    from epsm_lca.replacement import ServiceLife

    house = portfolio["house"]
    candidate = RenovationCatalogue.load(Catalogue.load()).get("replace_window.u_0_90")
    resolved = resolve_candidate(house, candidate)

    def windows(years):
        return RenovationMeasure(
            "own.windows",
            "envelope",
            "Own windows",
            "The catalogue window, defined by hand",
            "window",
            operations=resolved.operations,
            target_element_ids=resolved.target_element_ids,
            service_life_years=years,
        )

    def replacement(measure, folder, **options):
        packages = [RenovationPackage("Windows", [measure])]
        run = Portfolio([house], weather=portfolio.weather).evaluate(
            packages, factors=FACTORS, directory=tmp_path / folder, **options
        )
        return run.rows[1]

    catalogue = replacement("replace_window.u_0_90", "catalogue")
    own = replacement(windows(candidate.service_life_years), "own")
    assert own["coverage"]["carbon_b4"] == "covered"
    assert own["carbon_b4_kgco2e"] == pytest.approx(catalogue["carbon_b4_kgco2e"])
    assert own["carbon_total_kgco2e"] is not None

    # 20 years means replacements in years 20 and 40; 40 years means one.
    parts = {
        years: replacement(windows(years), f"own-{years}")["carbon_b4_kgco2e"]
        for years in (20.0, 60.0)
    }
    once = own["carbon_b4_kgco2e"] - parts[60.0]
    assert once > 0
    assert parts[20.0] - parts[60.0] == pytest.approx(2 * once)

    chosen = {"service_lives": {"own.windows": ServiceLife(60, "Test")}}
    given = replacement(windows(20.0), "given", assessment=chosen)
    assert given["carbon_b4_kgco2e"] == pytest.approx(parts[60.0])

    unknown = replacement(windows(None), "unknown")
    assert unknown["carbon_b4_kgco2e"] is None
    assert "own.windows: service life is missing" in unknown["missing"]


def _declared(record, identifier, certificate="efter_v260:1", **fields):
    """The synthetic record with a measured twelve-month declaration of its own."""
    from dataclasses import replace

    fields = {
        "EgiBeraknatVarde": "Nej",
        "EgiForstaArManad": "2207",
        "EgiSistaArManad": "2306",
        **fields,
    }
    return replace(
        record,
        building_id=identifier,
        facts={**record.facts, "municipality_code": "1480"},
        certificates=tuple(
            {**c, "certificate_id": certificate} for c in record.certificates
        ),
        observations=(
            *({**o, "certificate_id": certificate} for o in record.observations),
            *(
                {
                    "certificate_id": certificate,
                    "source_field": name,
                    "raw_values": [str(value)],
                    "mapping_status": "verified",
                }
                for name, value in fields.items()
            ),
        ),
    )


def _declared_records():
    pytest.importorskip("epsm_db")
    from dataclasses import replace

    from test_record_building import _record

    flats = _record("multi_family", 1977, storeys=3)
    return [
        _declared(flats, "one", EgiFjarrvarmeUPPV=27000, EgiFjarrvarmeVV=5400),
        _declared(flats, "two", "fore_v260:2", EgiFjarrvarme=32400, EgiVVBered=5400),
        _declared(flats, "pump", EgiPumpMarkUPPV=9000),
        _declared(flats, "calculated", EgiBeraknatVarde="Ja", EgiFjarrvarmeUPPV=9000),
        replace(flats, building_id="undeclared", certificates=(), observations=()),
        replace(flats, building_id="broken", geometry=None),
    ]


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_measured_use_and_declared_heating_need_no_helper_code(
    weather, tmp_path, detail
):
    from epsm_data.profiles import select_epc_comparison_terms

    records = _declared_records()[:3]
    options = {"weather": weather, "detail": detail, "heating": "district_heat"}
    normal = Portfolio.from_stock(records[:1], **options)
    measured = Portfolio.from_stock(
        records, use="measured", labels={"one": "House A"}, **options
    )
    assert any("Sveby normal use" in note for note in normal.assumptions["one"])
    assert any("Measured use" in note for note in measured.assumptions["House A"])

    plain = normal.evaluate([], directory=tmp_path).rows[0]
    results = measured.evaluate([], directory=tmp_path)
    assert plain["use"] == "normal" and results.rows[0]["use"] == "measured"
    assert plain["heating_setpoint_c"] == 21
    assert results.rows[0]["heating_setpoint_c"] == 22.5
    assert results.rows[0]["space_heating_kwh"] > plain["space_heating_kwh"]

    first = results.rows[0]
    assert first["space_heating_kwh"] == first["district_heat_kwh"]
    assert first["electricity_kwh"] > 0  # fans

    table = results.table("epc")
    one, two, pump = table
    assert one["building"] == "House A"
    assert one["declared_heating_kwh_m2"] == two["declared_heating_kwh_m2"] == 100
    assert one["declared_hot_water_kwh_m2"] == two["declared_hot_water_kwh_m2"] == 20
    assert one["declared_period"] == "2022-07 to 2023-06"
    terms = select_epc_comparison_terms("multi_family", municipality_code="1480").values
    airing = terms["window_airing_kwh_m2_year"]
    circulation = terms["hot_water_circulation_kwh_m2_year"]
    assert one["window_airing_kwh_m2"] == pytest.approx(airing)
    assert one["simulated_heating_kwh_m2"] == pytest.approx(
        results.rows[0]["space_heating_kwh"] / 270 + airing + circulation
    )
    assert one["difference_percent"] == pytest.approx(
        one["simulated_heating_kwh_m2"] - 100
    )
    assert pump["difference_percent"] is None
    assert "heat pump, the model's is district heat" in pump["not_compared"][0]
    assert any("Weather is not corrected" in note for note in table.notes)
    assert not any("use='measured'" in note for note in table.notes)
    normal_table = normal.evaluate([], directory=tmp_path).table("epc")
    assert any("use='measured'" in n for n in normal_table.notes)


def test_added_terms_pass_through_the_heating_system(weather, tmp_path):
    records = [_declared_records()[2]]
    row = Portfolio.from_stock(records, weather=weather, detail="record").evaluate(
        [], directory=tmp_path
    )
    pump = row.table("epc")[0]
    airing_as_heat = 3.6
    assert pump["difference_percent"] is not None
    assert 0 < pump["window_airing_kwh_m2"] < airing_as_heat / 2


def test_buildings_without_a_usable_declaration_say_why(weather, tmp_path):
    records = _declared_records()
    results = Portfolio.from_stock(
        records[3:], weather=weather, detail="simple", storey_height_m=3
    )
    # Without a declaration the storey count is unknown, so the simple route skips it.
    assert [item["building"] for item in results.skipped] == ["undeclared", "broken"]
    assert "1 of 3 buildings ready" in repr(results.check())
    assert results.check().table()[1]["ready"] == "left out"
    results = results.evaluate([], directory=tmp_path)
    row = results.table("epc")[0]
    assert row["difference_percent"] is None
    assert "the declared energy is calculated, not measured" in row["not_compared"]
    assert results.table().heading[0] == "1 of 3 buildings simulated."
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.load_workbook(results.export(tmp_path / "epc.xlsx"))
    assert book.sheetnames[-1] == "epc" and book["epc"].max_row == 2


def test_epc_view_and_plot(results, weather, tmp_path):
    none = results.table("epc")
    assert [row["building"] for row in none] == ["house", "block"]
    assert none[0]["not_compared"] == (
        "no energy declaration is stored with this building",
    )
    pytest.importorskip("matplotlib")
    compared = Portfolio.from_stock(_declared_records()[:3], weather=weather)
    figure = compared.evaluate([], directory=tmp_path).plot("epc")
    texts = [text.get_text() for text in figure.axes[0].texts]
    assert texts[2] == "not compared" and texts[0].endswith(" %")


def test_each_carrier_has_its_own_column(results):
    rows = results.rows
    for row in rows:
        carriers = row["delivered_by_carrier"]
        assert row["district_heat_kwh"] == carriers.get("district_heat", 0.0)
        assert row["electricity_kwh"] == carriers.get("electricity", 0.0)
        assert row["fuel_kwh"] == 0.0
    block = next(row for row in rows if row["building"] == "block")
    assert block["space_heating_kwh"] == block["district_heat_kwh"]
    assert rows[-1]["space_heating_kwh"] <= rows[-1]["electricity_kwh"]
    old = [{k: v for k, v in row.items() if k != "fuel_kwh"} for row in rows]
    assert PortfolioResults(old).table("energy")[0]["fuel_kwh"] is None


def test_run_files_stay_out_of_the_working_folder(portfolio, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    results = Portfolio([portfolio["house"]], weather=portfolio.weather).evaluate([])
    assert not list(tmp_path.iterdir())
    assert list(results.directory.rglob("evaluation.json"))
    assert results.filter(building="house").directory == results.directory


def test_labels_and_the_declared_construction_year(weather):
    from dataclasses import replace

    record = _declared_records()[0]
    record = replace(
        record, facts={**record.facts, "construction_year": None}, building_id="id-1"
    )
    built = Portfolio.from_stock([record], weather=weather, labels={"id-1": "Flats"})
    assert built["Flats"].construction_year == 1977
    assert built["Flats"].to_dict()["source_record"]["building_id"] == "id-1"
    assert any(
        "1977 from the energy declaration" in n for n in built.assumptions["Flats"]
    )
    with pytest.raises(
        ValueError, match="1 of 1 labels are for buildings that are not in the"
    ):
        Portfolio.from_stock([record], weather=weather, labels={"id-2": "Other"})
    with pytest.raises(ValueError, match="use is 'normal'"):
        Portfolio.from_stock([record], weather=weather, use="real")


def test_worker_processes_keep_the_declaration(weather, tmp_path):
    portfolio = Portfolio.from_stock(
        _declared_records()[:2], weather=weather, use="measured"
    )
    here = portfolio.evaluate([], directory=tmp_path / "a").table("epc")
    there = portfolio.evaluate([], workers=2, directory=tmp_path / "b").table("epc")
    assert list(here) == list(there)


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_a_wrong_option_is_named_once_with_the_valid_ones(weather, detail):
    options = {"weather": weather, "detail": detail}
    with pytest.raises(TypeError, match="no option heatng; choose from .*heating"):
        Portfolio.from_stock([], heatng="district_heat", **options)
    with pytest.raises(ValueError, match="heating is one of district_heat"):
        Portfolio.from_stock([], heating="district heating", **options)
    with pytest.raises(ValueError, match="ventilation is one of S, F, FT, FTX"):
        Portfolio.from_stock([], ventilation="ftx", **options)


def test_filter_takes_a_package_id_and_refuses_unknown_names(results):
    by_name = results.filter(package="Heat pump")
    assert len(by_name) and by_name.rows == results.filter(package="heat_pump").rows
    assert len(results.filter(package="Baseline")) == 2
    with pytest.raises(ValueError, match="choose from Baseline, Envelope, Heat pump"):
        results.filter(package="windows_ftx")
    with pytest.raises(ValueError, match="choose from house, block"):
        results.filter(building="House")


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_a_named_building_keeps_its_identifier_private(weather, tmp_path, detail):
    from dataclasses import replace

    first, second = _declared_records()[:2]
    hidden = "1a2b3c4d-secret"
    records = [
        replace(first, building_id=hidden),
        replace(second, building_id=f"{hidden}-2", facts={}, observations=()),
    ]
    portfolio = Portfolio.from_stock(
        records,
        weather=weather,
        detail=detail,
        labels={hidden: "House A", f"{hidden}-2": "House B"},
    )
    assert portfolio.skipped
    results = portfolio.evaluate([], directory=tmp_path / "runs")
    shown = [repr(portfolio.check().table()), str(portfolio.skipped)]
    shown += [str(list(results.table(view))) for view in ("trust", "all", "epc")]
    for name in ("results.csv", "results.json"):
        shown.append(results.export(tmp_path / name).read_text(encoding="utf-8"))
    assert not any(hidden in text for text in shown)
    saved = json.loads(shown[-1])["settings"]["weather"]
    assert set(saved) == {"calendar_year", "weather_sha256", "note"}
    assert Path(weather.path).name not in shown[-1]
    plain = Portfolio.from_stock(records, weather=weather, detail=detail)
    path = plain.evaluate([], directory=tmp_path / "plain").export(tmp_path / "p.json")
    named = json.loads(path.read_text(encoding="utf-8"))["settings"]["weather"]
    assert named["epw_path"] == Path(weather.path).name


def test_epc_view_warns_about_normal_use_and_large_overestimates(weather, tmp_path):
    from epsm.portfolio_results import EPC_COLUMNS

    records = _declared_records()[:2]
    results = Portfolio.from_stock(records, weather=weather).evaluate(
        [], directory=tmp_path
    )
    table = results.table("epc")
    assert "2 of 2 compared buildings" in table.heading[-1]
    assert tuple(table[0]) == tuple(EPC_COLUMNS)
    assert "not_compared" in table.columns and len(table.columns) < 8
    rows = results.rows
    rows[0]["epc"]["difference_percent"] = 45.0
    notes = PortfolioResults(rows).table("epc").notes
    assert any("above the declaration: one." in note for note in notes)
    pytest.importorskip("matplotlib")
    axis = results.plot("epc").axes[0]
    assert "normal use, not actual use" in axis.get_title(loc="left")


def test_groups_are_weighted_by_floor_area(results):
    rows = results.rows
    groups = {"house": "Homes", "block": "Homes"}
    table = results.table(groups=groups)
    assert table[0]["group"] == "Homes" and table[0]["buildings"] == "2 of 2"
    base = [row for row in rows if not row["stage"]]
    area = sum(row["reference_area_m2"] for row in base)
    assert table[0]["reference_area_m2"] == pytest.approx(area)
    assert table[0]["delivered_kwh_m2"] == pytest.approx(
        sum(row["delivered_kwh"] for row in base) / area
    )
    assert table[0]["space_heating_kwh_m2"] == pytest.approx(
        sum(row["space_heating_kwh"] for row in base) / area
    )
    assert len(table) == len({(row["package"], row["stage"]) for row in rows})
    rows[0]["carbon_total_kgco2e"] = None
    gap = PortfolioResults(rows).table(groups=groups)
    assert gap[0]["carbon_total_kgco2e_m2"] is None
    alone = results.table(groups={"block": "Blocks"})
    assert alone.heading == ("Buildings without a group, not included: 1.",)
    with pytest.raises(
        ValueError, match="1 names that are not buildings.*house, block"
    ):
        results.table(groups={"other": "Homes"})
    with pytest.raises(ValueError, match="'summary' and 'epc'"):
        results.table("cost", groups=groups)


def test_declared_energy_by_group_leaves_out_what_cannot_be_compared(weather, tmp_path):
    results = Portfolio.from_stock(
        _declared_records()[:3], weather=weather, heating="district_heat"
    ).evaluate([], directory=tmp_path)
    names = results.buildings
    one, two, _ = results.table("epc")
    (row,) = results.table("epc", groups=dict.fromkeys(names, "All"))
    assert row["buildings"] == "2 of 3"
    assert row["declared_hot_water_kwh_m2"] == pytest.approx(20)
    areas = one["reference_area_m2"], two["reference_area_m2"]
    simulated = one["simulated_heating_kwh_m2"], two["simulated_heating_kwh_m2"]
    assert row["simulated_heating_kwh_m2"] == pytest.approx(
        sum(a * s for a, s in zip(areas, simulated)) / sum(areas)
    )
    assert row["difference_percent"] == pytest.approx(
        row["simulated_heating_kwh_m2"] - 100
    )


def test_neighbour_and_hot_water_assumptions_fit_the_run(weather):
    record = _declared_records()[0]
    options = {"weather": weather, "detail": "record", "use": "measured"}
    alone = Portfolio.from_stock([record], **options)
    xmin, ymin, xmax, _ = record.geometry.bounds
    from shapely.geometry import box

    rows = [
        {
            "id": "n",
            "height_m": 9.0,
            "geometry": box(xmax + 8, ymin, xmax + 18, ymin + 10),
        }
    ]
    beside = Portfolio.from_stock([record], context_rows=rows, **options)
    lonely = " ".join(alone[0].assumptions)
    shaded = " ".join(beside[0].assumptions)
    assert "No shading neighbours" in lonely and "No shading neighbours" not in shaded
    assert "shade this one: 1" in shaded
    assert "Hot water uses" in shaded and "not measured consumption" not in shaded


def test_record_models_count_the_replacement_of_what_they_have(weather, tmp_path):
    record = _declared_records()[0]
    built = Portfolio.from_stock(
        [record], weather=weather, detail="record", heating="district_heat"
    )
    assert built[0].construction_year == 1977
    row = built.evaluate([], directory=tmp_path / "a").rows[0]
    assert any("counted from 1977" in note for note in row["assumptions"])
    built[0].construction_year = None
    without = built.evaluate([], directory=tmp_path / "b").rows[0]
    assert row["delivered_kwh"] == without["delivered_kwh"]
    assert row["carbon_total_kgco2e"] > without["carbon_total_kgco2e"]
    assert row["global_cost"] > without["global_cost"]


def test_ready_made_packages_by_name(portfolio, tmp_path):
    house = Portfolio([portfolio["house"]], weather=portfolio.weather)
    drop = {"evaluation_id", "provenance_id"}
    named, built = (
        [
            {k: v for k, v in row.items() if k not in drop}
            for row in house.evaluate(packages, directory=tmp_path / folder).rows
        ]
        for folder, packages in (
            ("a", "heat_pump"),
            ("b", [RenovationPackage.standard("heat_pump")]),
        )
    )
    assert named == built and named[1]["package"] == "Heat pump"
    with pytest.raises(ValueError, match="'heatpump'; choose one of .*heat_pump"):
        house.evaluate(["heatpump"])


def test_pandas_goes_in_and_out(weather, results, tmp_path):
    pandas = pytest.importorskip("pandas")
    labels = pandas.Series({"one": "House A", "two": "House B"})
    records = _declared_records()[:2]
    named = Portfolio.from_stock(records, weather=weather, labels=labels)
    table = named.evaluate([], directory=tmp_path).table("epc")
    frame = table.to_dataframe()
    assert list(frame.columns) == list(table[0])
    assert frame.set_index("building").loc["House A", "declared_heating_kwh_m2"] == 100
    assert frame["not_compared"].tolist() == ["", ""]
    for view in ("summary", "energy", "trust", "all"):
        assert len(results.table(view).to_dataframe()) == len(results)


@pytest.fixture(scope="module")
def street(weather, tmp_path_factory):
    """Three declared blocks in two groups, with a ready-made package."""
    from dataclasses import replace

    first = _declared_records()[0]
    records = [replace(first, building_id=f"id-{n}") for n in range(3)]
    names = {"id-0": "House A", "id-1": "House B", "id-2": "House C"}
    groups = {"id-0": "Pilot", "id-1": "North", "id-2": "North"}
    return Portfolio.from_stock(
        records, weather=weather, use="measured", labels=names, groups=groups
    ).evaluate(["windows_ftx", "heat_pump"], directory=tmp_path_factory.mktemp("s"))


def test_savings_use_one_heating_basis_for_every_package(street):
    base, windows, pump = street.rows[:3]
    epc = street.table("epc")[0]
    assert base["heating_kwh_m2"] == pytest.approx(epc["simulated_heating_kwh_m2"])
    added = base["heating_added_kwh_m2"]
    assert windows["heating_added_kwh_m2"] == pytest.approx(added) and added > 0
    assert 0 < pump["heating_added_kwh_m2"] < added / 2  # divided by the COP
    assert windows["package_id"] == "windows_ftx" and base["package_id"] is None

    savings = street.savings()
    assert len(savings) == 6 and savings[0]["building"] == "House A"
    saved = base["heating_kwh_m2"] - windows["heating_kwh_m2"]
    assert savings[0]["heating_saving_kwh_m2"] == pytest.approx(saved)
    assert savings[0]["heating_saving_percent"] == pytest.approx(
        100 * saved / base["heating_kwh_m2"]
    )
    assert savings[0]["carbon_saving_kgco2e_m2"] == pytest.approx(
        windows["carbon_saving_kgco2e"] / windows["reference_area_m2"]
    )
    grouped = street.savings(groups=True)
    assert [row["group"] for row in grouped] == ["Pilot"] * 2 + ["North"] * 2
    assert grouped[2]["buildings"] == "2 of 2"
    assert grouped[2]["heating_saving_kwh_m2"] == pytest.approx(saved)


def test_a_missing_cost_is_not_a_saving_of_zero(street):
    rows = street.rows
    rows[1]["global_cost"] = None
    savings = PortfolioResults(rows).savings()
    assert savings[0]["cost_saving_m2"] is None
    assert savings[0]["cost_saving_percent"] is None
    assert savings[1]["cost_saving_m2"] is not None
    assert any("not complete" in note for note in savings.notes)


def test_compare_buildings_and_groups(street):
    pytest.importorskip("pandas")
    simulated, declared = street.compare("Pilot", "North")
    assert simulated["difference"] == pytest.approx(0)
    assert declared["Pilot"] == declared["North"] == pytest.approx(100)
    table = street.compare("House A", "North", package="windows_ftx")
    saving = street.savings()[0]["heating_saving_percent"]
    assert table[0]["difference_percent"] == pytest.approx(-saving)
    assert table["difference"][1] == pytest.approx(0)
    assert "House A with Windows and FTX, North as it is" in " ".join(table.notes)
    with pytest.raises(ValueError, match="No building or group 'South'.*Pilot"):
        street.compare("House A", "South")
    with pytest.raises(ValueError, match="two different"):
        street.compare("North", "North")
    with pytest.raises(KeyError, match="No column 'diff'"):
        table["diff"]


def test_groups_given_once_serve_every_table(street, results, weather):
    assert street.table(groups=True)[0]["group"] == "Pilot"
    assert street.table("epc", groups=True)[1]["buildings"] == "2 of 2"
    only = street.filter(building="House B")
    assert [row["group"] for row in only.savings(groups=True)] == ["North"] * 2
    north = street.filter(group="North")
    assert north.buildings == ("House B", "House C")
    assert [row["building"] for row in north.savings()][::2] == ["House B", "House C"]
    with pytest.raises(ValueError, match="No group 'South'.*Pilot, North"):
        street.filter(group="South")
    with pytest.raises(ValueError, match="not buildings") as error:
        street.savings(groups={"id-0": "Pilot"})
    assert "id-0" not in str(error.value)
    assert any("not the heat demand" in note for note in street.savings().notes)
    with pytest.raises(ValueError, match=r"from_stock\(groups="):
        results.savings(groups=True)
    with pytest.raises(ValueError, match="1 of 1 groups.*set_index"):
        Portfolio.from_stock(
            _declared_records()[:1], weather=weather, groups={"id-9": "North"}
        )


def test_measure_without_example_price_is_priced_from_the_cost_model(weather, tmp_path):
    """A roof board has no example price; Data's fitted cost model gives one (#370)."""
    office = dict(
        footprint=box(0, 0, 45, 15),
        category="office",
        construction_year=1972,
        storeys=4,
        storey_height_m=3.3,
    )
    portfolio = Portfolio.from_archetypes([office], weather=weather)
    board = "insulate_roof.roof_stone_wool_board_150"
    floor = "insulate_basement.floor_eps_45_screed_50"
    rows = portfolio.evaluate(
        [RenovationPackage("Roof", [board]), RenovationPackage("Floor", [floor])],
        directory=tmp_path,
    ).rows
    roof = next(row for row in rows if row["package"] == "Roof")
    assert roof["status"] == "complete" and roof["investment"] > 0
    assert any(
        note.startswith(f"{board} is priced from Data's cost model")
        and "roof membrane is not included" in note
        for note in roof["assumptions"]
    )
    baseline = next(row for row in rows if row["package"] == "Baseline")
    assert not any(board in note for note in baseline["assumptions"])
    # The floor's kind of work has no fitted factor, so it stays unpriced and says so.
    ground = next(row for row in rows if row["package"] == "Floor")
    assert ground["status"] == "incomplete" and ground["investment"] is None
    assert any(f"no cost estimate for {floor}" in gap for gap in ground["missing"])


def test_results_say_when_a_package_ran_without_a_measure(portfolio, tmp_path, caplog):
    """A complete row can lack a measure; the results must not be silent about it (#369)."""
    package = RenovationPackage(
        "Walls and attic",
        ["insulate_wall.stone_wool_100", "insulate_roof.attic_loose_glass_wool_200"],
    )
    with caplog.at_level("WARNING"):
        results = portfolio.evaluate([package], factors=FACTORS, directory=tmp_path)
    left_out = results.measures_left_out
    assert {building for building, _, _ in left_out} == {"house", "block"}
    assert all(
        name == "Walls and attic"
        and reason.startswith("insulate_roof.attic_loose_glass_wool_200")
        for _, name, reason in left_out
    )
    assert "2 with a measure left out" in repr(results)
    for view in ("energy", "carbon", "cost", "trust"):
        text = str(results.table(view))
        assert "Measures left out because they do not fit the building" in text
        assert "Walls and attic, on house, block: insulate_roof.attic" in text
    assert any(
        "'Walls and attic' was applied without insulate_roof.attic_loose_glass_wool_200"
        " on 2 of 2 buildings" in record.getMessage()
        for record in caplog.records
    )
    # A package that fits nowhere has its own row status and is not repeated here.
    attic = RenovationPackage(
        "Attic only", ["insulate_roof.attic_loose_glass_wool_200"]
    )
    alone = portfolio.evaluate([attic], factors=FACTORS, directory=tmp_path / "attic")
    assert alone.measures_left_out == ()


def test_archetype_office_needs_no_database_package(weather, monkeypatch):
    """An office's calendar is spread weekdays, which epsm_db has no part in (#365)."""
    import sys

    for name in [n for n in sys.modules if n.split(".")[0] == "epsm_db"]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.delitem(sys.modules, "epsm.record_assembly", raising=False)
    monkeypatch.setitem(sys.modules, "epsm_db", None)
    office = dict(
        footprint=box(0, 0, 45, 15),
        category="office",
        construction_year=1972,
        storeys=4,
        storey_height_m=3.3,
    )
    portfolio = Portfolio.from_archetypes([office], weather=weather)
    notes = portfolio.assumptions["building-1"]
    assert any("225 weekdays spread evenly" in note for note in notes)
    fraction = portfolio["building-1"].operation.occupancy_fraction.annual_values
    assert sum(any(fraction[24 * n : 24 * n + 24]) for n in range(365)) == 225
