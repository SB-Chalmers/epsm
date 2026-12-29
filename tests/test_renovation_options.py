"""Pick renovation options, insulate with own layers, see progress and view a building."""

import sys
from types import SimpleNamespace

import pytest

import epsm
from epsm import Portfolio, RenovationPackage, StagedPackage, renovation_options
from epsm._progress import with_progress

HEMP, GYPSUM = "6000000201", "6000000020"


@pytest.fixture(scope="module")
def options():
    return renovation_options()


@pytest.fixture(scope="module")
def sample():
    from epsm_core import Footprint, Weather
    from epsm_rc import __file__ as rc

    from epsm.portfolio import building_from_archetype

    houses = [
        building_from_archetype(
            Footprint.rectangle(12, 8),
            category="multi_family",
            construction_year=1955,
            storeys=2,
            storey_height_m=2.7,
            identifier=name,
        )[0]
        for name in ("a", "b")
    ]
    weather = Weather.from_epw(rc.replace("__init__.py", "data/epw/goteborg.epw"))
    return Portfolio(houses, weather=weather)


@pytest.fixture(scope="module")
def materials():
    from epsm_data import Material

    if not hasattr(Material, "from_boverket"):
        pytest.skip("needs epsm_data with Material.from_boverket")
    return Material


def test_every_option_is_listed_and_can_be_picked(options):
    table = options.table()
    assert len(table) == len(options) > 20
    assert {"wall", "attic", "window", "ventilation", "heating"} <= set(options.parts)
    walls = options.table("wall")
    assert {row["part"] for row in walls} == {"wall"}
    assert "outside" in repr(walls) and "insulation_mm" in repr(walls)
    assert not any("seal_envelope" in row["option_id"] for row in table)


def test_pick_by_material_thickness_side_and_u_value(options):
    walls = options.pick("wall", material="stone wool", thickness_mm=100)
    assert walls.candidate_id == "insulate_wall.stone_wool_100"
    inside = options.pick("wall", material="Stone wool", side="inside")
    assert inside.candidate_id == "insulate_wall.interior_stone_wool_70"
    assert options.pick("window", u_value=0.90).candidate_id == "replace_window.u_0_90"
    assert options.pick("attic", material="wood fibre").candidate_id.endswith("300")
    assert "ftx_080" in options.pick("ventilation", material="FTX 0.80").candidate_id


def test_several_matches_or_none_list_the_options(options):
    with pytest.raises(ValueError, match="(?s)4 options match.*100 mm.*200 mm"):
        options.pick("wall", material="stone wool")
    with pytest.raises(ValueError, match=r"(?s)No wall option.*100 mm.*insulate\("):
        options.pick("wall", material="stone wool", thickness_mm=150)
    with pytest.raises(ValueError, match="choose one of wall"):
        options.table("chimney")
    with pytest.raises(ValueError, match="'inside'"):
        options.pick("wall", side="in")


def test_a_picked_option_equals_its_id(options):
    picked = RenovationPackage("Windows", options.pick("window", u_value=0.90))
    assert picked == RenovationPackage("Windows", ["replace_window.u_0_90"])


def test_own_hemp_lining_from_material_to_result(options, sample, materials, tmp_path):
    hemp = materials.from_boverket(HEMP)
    gypsum = materials.from_boverket(GYPSUM, conductivity=0.25)
    lining = [hemp.layer(thickness_mm=120), gypsum.layer(thickness_mm=13)]
    walls = options.insulate(
        "wall", lining, side="inside", name="Hemp lining", service_life_years=40
    )
    package = RenovationPackage("Hemp walls", [walls])
    results = sample.evaluate([package], directory=tmp_path)
    before, after = results.rows[:2]
    assert after["heating_kwh_m2"] < before["heating_kwh_m2"]

    # The same numbers by hand, from Boverket's and CO2data's values per kg.
    area = sum(
        element.area_m2
        for element in sample["a"].elements
        if element.role.value == "EXT_WALL" and element.boundary == "Outdoors"
    )
    hemp_kg, gypsum_kg = area * 0.120 * 36, area * 0.013 * 710
    carbon = gypsum.embodied_carbon
    new = hemp_kg * (0.805 + 0.144 + 0.0664) + gypsum_kg * (
        carbon.A1_A3_conservative + carbon.A4_transport + carbon.A5_conservative
    )
    assert after["carbon_a1_a5_kgco2e"] == pytest.approx(new)
    # Once in 50 years, after 40: made again, and the old lining taken away.
    waste = hemp_kg * (0.00899 + 0.02) + gypsum_kg * (0.00899 + 0.0046)
    replaced = after["carbon_b4_kgco2e"] - before["carbon_b4_kgco2e"]
    assert replaced == pytest.approx(new + waste)
    # No price was given, so the cost is missing and never zero.
    assert after["investment"] is None
    assert after["carbon_total_kgco2e"] is not None

    parallel = sample.evaluate([package], workers=2, directory=tmp_path / "parallel")
    assert parallel.rows[1]["carbon_total_kgco2e"] == after["carbon_total_kgco2e"]


def test_own_measure_in_a_staged_package(options, sample, materials, tmp_path):
    hemp = materials.from_boverket(HEMP)
    attic = options.insulate("wall", hemp.layer(thickness_mm=60), service_life_years=40)
    staged = StagedPackage(
        "Step by step",
        [
            (2027, RenovationPackage("Hemp", [attic])),
            (2035, RenovationPackage.standard("heat_pump")),
        ],
    )
    rows = sample.evaluate([staged], directory=tmp_path).rows
    assert attic.candidate_id in str(rows[1]["measures"])


def test_progress_line(capsys):
    assert with_progress(iter("ab"), 2, True) == ["a", "b"]
    shown = capsys.readouterr().out
    assert "0 of 2 buildings done" in shown and "2 of 2 buildings done" in shown
    # A script stays silent unless it asks.
    assert with_progress(iter("ab"), 2) == ["a", "b"]
    assert capsys.readouterr().out == ""


def test_view_hands_the_scene_to_the_viewer(sample, monkeypatch):
    seen = {}

    def scene_widget(scene, *, height):
        seen.update(scene=scene, height=height)
        return "widget"

    fake = SimpleNamespace(scene_widget=scene_widget)
    monkeypatch.setitem(sys.modules, "epsm_viewer", fake)
    assert sample["a"].view(height=400) == "widget"
    assert seen["height"] == 400 and seen["scene"]["schema"] == "epsm.scene/1"
    monkeypatch.setitem(sys.modules, "epsm_viewer", None)
    with pytest.raises(ImportError, match=r"epsm_viewer\[notebook\]"):
        sample["a"].view()


def test_renovation_options_is_public():
    assert "renovation_options" in epsm.__all__


def test_still_picture_shows_what_faces_the_viewer(sample):
    pytest.importorskip("matplotlib")
    from matplotlib import pyplot

    building = sample["a"]
    legend = building.plot().axes[0].get_legend()
    assert [text.get_text() for text in legend.get_texts()] == [
        "Wall",
        "Roof",
        "Window",
    ]
    # Straight from the south: two storeys of one facade, and each has a window.
    figure, ax = pyplot.subplots()
    assert building.plot(azimuth=180, elevation=0, ax=ax) is figure
    assert len(ax.patches) == 4
    pyplot.close(figure)


@pytest.mark.parametrize("detail", ["simple", "record"])
def test_log_says_what_each_building_was_built_from(detail, caplog, sample):
    pytest.importorskip("epsm_db")
    from dataclasses import replace

    from test_record_building import _record

    record = replace(_record("multi_family", 1977, storeys=3), building_id="id-1")
    with caplog.at_level("INFO", logger="epsm.portfolio"):
        built = Portfolio.from_stock(
            [record],
            weather=sample.weather,
            detail=detail,
            labels={"id-1": "House A"},
            overrides={"id-1": {"construction_year": 1965, "ventilation": "FTX"}},
        )
    (line,) = [r.getMessage() for r in caplog.records if r.name == "epsm.portfolio"]
    assert line.startswith("House A: multi-family, built 1965 (given by you)")
    assert "mf_se02" in line and "'existing' (as built), assumed" in line
    assert "ventilation FTX (given)" in line and "id-1" not in line
    assert any(text.startswith("Model: ") for text in built.assumptions["House A"])


def test_chosen_renovation_state_is_not_called_assumed(sample):
    pytest.importorskip("epsm_db")
    from test_record_building import _record

    built = Portfolio.from_stock(
        [_record("multi_family", 1977)],
        weather=sample.weather,
        detail="record",
        renovation_state="standard",
    )
    (notes,) = built.assumptions.values()
    assert any("'standard', chosen by you" in text for text in notes)


def test_console_leaves_out_repeated_steps(capsys):
    from logging import getLogger

    from epsm import configure_logging, reset_logging

    def log():
        getLogger("epsm_data.catalogue").info("catalogue load started")
        getLogger("epsm.portfolio").info("House A: office")
        return capsys.readouterr().err

    try:
        configure_logging()
        shown = log()
        assert "House A" in shown and "catalogue load" not in shown
        configure_logging(package_levels={"epsm_data": "INFO"})
        assert "catalogue load" in log()
        configure_logging(console_level="DEBUG")
        assert "catalogue load" in log()
    finally:
        reset_logging()
