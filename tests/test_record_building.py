"""A record model becomes an authoring Building that either engine can run (#37)."""

from dataclasses import replace
from importlib.resources import files

import pytest

pytest.importorskip("epsm_core")
db = pytest.importorskip("epsm_db")
epsm_rc = pytest.importorskip("epsm_rc")
from test_archetype_consumers import _legacy_record  # noqa: E402

import epsm  # noqa: E402
import epsm.record_assembly as lr  # noqa: E402


@pytest.fixture
def weather():
    return files("epsm_rc") / "data/epw/goteborg.epw"


def _record(kind, year, *, pitched=False, basements=0, storeys=1):
    """The synthetic record, with a measured roof form, basement and storey count."""
    record = _legacy_record(year)
    heights = tuple(
        dict(
            height,
            roof_form="pitched_ridge" if pitched else "flat",
            eave_height_m=3.0 * storeys,
            ridge_height_m=3.0 * storeys + (2.5 if pitched else 0.0),
            representative_height_m=3.0 * storeys + (1.0 if pitched else 0.0),
        )
        for height in record.heights
    )
    counts = {
        "EgenAntalPlan": storeys,
        "EgenAntalKallarplan": basements,
        "EgenAtemp": 90 * storeys,
    }
    observations = tuple(
        dict(row, raw_values=[str(counts[row["source_field"]])])
        if row["source_field"] in counts
        else row
        for row in record.observations
    )
    return replace(
        record, type=db.BuildingType(kind), heights=heights, observations=observations
    )


def _model(record, weather):
    model, receipt = lr.EPSMBuilding.from_record(
        record, weather=weather, preflight=False
    )
    assert model is not None, receipt.errors
    return model


@pytest.mark.parametrize("kind", ["multi_family", "single_family", "office", "school"])
@pytest.mark.parametrize("year", [1930, 1977, 2010])
def test_flat_roof_building_reproduces_the_record_model(kind, year, weather):
    model = _model(_record(kind, year), weather)
    building = model.to_building()
    assert isinstance(building, epsm.Building)
    assert lr.record_building_differences(model, model.spec.climate.epw_path) == []


@pytest.mark.parametrize("kind", ["multi_family", "office"])
def test_cold_attic_differs_only_in_its_gable_walls(kind, weather):
    catalogue = pytest.importorskip("epsm_data").Catalogue.load()
    if not hasattr(catalogue, "weather_shell"):
        pytest.skip("needs Catalogue.weather_shell (epsm_data#115)")
    model = _model(_record(kind, 1977, pitched=True, storeys=2), weather)
    differences = lr.record_building_differences(model, model.spec.climate.epw_path)
    assert len(differences) == 1
    assert differences[0].startswith("surface_constructions:")
    assert "attic_Wall" in differences[0]


def test_heated_basement_routes_agree_on_the_floor_above_it(weather):
    model = _model(_record("multi_family", 1977, basements=1, storeys=3), weather)
    assert model.spec.geometry.basement_conditioned
    differences = lr.record_building_differences(model, model.spec.climate.epw_path)
    # Since epsm_core#158 both routes give that floor the intermediate-floor
    # construction, so nothing differs.
    assert differences == []


def test_older_data_without_weather_shell_is_named(weather, monkeypatch):
    model = _model(_record("multi_family", 1977, pitched=True, storeys=2), weather)
    monkeypatch.setitem(model.authoring, "weather_shell", None)
    with pytest.raises(ValueError, match="weather shell"):
        model.to_building()


def test_model_without_its_construction_set_cannot_become_a_building(weather):
    model = _model(_record("multi_family", 1977), weather)
    bare = lr.EPSMBuilding(model.spec, model.type, model.receipt)
    with pytest.raises(ValueError, match="from_record"):
        bare.to_building()


def test_same_building_runs_in_rc(weather, tmp_path):
    model = _model(_record("multi_family", 1977), weather)
    settings = epsm_rc.RCSettings(
        airflow_policy="sensible_only_unlimited_supply",
        ground_policy="conductance_multiplier",
    )
    evaluation = model.to_building().simulate(
        engine="epsm_rc",
        weather=model.spec.climate.epw_path,
        settings=settings,
        directory=tmp_path,
    )
    # The synthetic record reports no heating system, so RC gives demand only.
    assert evaluation.energy.space_heating_demand_kwh_m2 > 0


@pytest.mark.parametrize(
    ("ventilation", "year", "expected"),
    [("F", 1977, 0.6), ("FTX", 1977, 2.0), ("FTX", 2022, 1.5), ("S", 1930, None)],
)
def test_record_models_take_sourced_fan_power(ventilation, year, expected, weather):
    model, receipt = lr.EPSMBuilding.from_record(
        _record("multi_family", year),
        weather=weather,
        preflight=False,
        overrides={"ventilation": ventilation, "heating": "district_heat"},
    )
    heating = model.spec.delivery.heating
    assert heating.specific_fan_power_w_per_l_s == expected
    if expected is None:
        assert "fan_power" not in receipt.identities
    else:
        assert receipt.identities["fan_power"]["w_per_l_s"] == expected
        assert "9:6" in receipt.identities["fan_power"]["source"]
        assert any(note.startswith("Fan power") for note in receipt.assumptions)
    assert (
        model.to_building().hvac.delivery.heating.specific_fan_power_w_per_l_s
        == expected
    )


def test_record_model_with_exhaust_fans_reports_complete_delivered_energy(
    weather, tmp_path
):
    model, _ = lr.EPSMBuilding.from_record(
        _record("multi_family", 1977),
        weather=weather,
        preflight=False,
        overrides={"ventilation": "F", "heating": "district_heat"},
    )
    settings = epsm_rc.RCSettings(
        airflow_policy="sensible_only_unlimited_supply",
        ground_policy="conductance_multiplier",
    )
    evaluation = model.to_building().simulate(
        engine="epsm_rc",
        weather=model.spec.climate.epw_path,
        settings=settings,
        directory=tmp_path,
    )
    delivered = evaluation.energy.delivered_by_carrier
    assert delivered["district_heat"] > 0 and delivered["electricity"] > 0
    assert evaluation.annual_energy() is not None


def _roof_with(weather, **given):
    record = _record("single_family", 1975, pitched=True, storeys=2)
    portfolio = epsm.Portfolio.from_stock(
        [record],
        weather=weather,
        detail="record",
        overrides={record.building_id: given},
    )
    (building,) = portfolio
    return building.geometry, " ".join(portfolio.assumptions[record.building_id])


@pytest.mark.parametrize(
    "given", [{"storey_height_m": 3.0}, {"storeys": 2, "storey_height_m": 2.8}]
)
def test_a_given_storey_height_under_the_eaves_keeps_the_pitched_roof(weather, given):
    geometry, assumptions = _roof_with(weather, **given)
    assert geometry.parts[0].roof.shape == "gable"
    assert geometry.parts[0].roof.topology == "cold_attic"
    assert geometry.parts[0].storey_elevations_m[-1] == pytest.approx(
        2 * given["storey_height_m"]
    )
    assert "recorded pitched roof is kept" in assumptions


def test_a_given_storey_height_above_the_eaves_gives_a_flat_roof(weather):
    geometry, assumptions = _roof_with(weather, storey_height_m=4.0)
    assert geometry.parts[0].roof.shape == "flat"
    assert geometry.parts[0].storey_elevations_m[-1] == pytest.approx(8.0)
    assert "above the recorded eaves at 6.0 m" in assumptions
