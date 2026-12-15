"""Boverket energy performance number and class for an evaluated case (epsm#207)."""

import pytest

from epsm.results import HOT_WATER_ASSUMPTION, EnergyResult

profiles = pytest.importorskip("epsm_data.profiles")
if not hasattr(profiles, "energy_class"):
    pytest.skip(
        "needs epsm_data with the Boverket energy class (data#182)",
        allow_module_level=True,
    )

AREAS = {
    "reference_m2": 100.0,
    "model_m2": 112.0,
    "reference_to_model_ratio": 0.89,
    "reference_basis": "load_reference",
}


def result(carriers, *, hot_water=2500.0, fans=True):
    scalars = {"space_heating_demand_kwh": 8000.0}
    if hot_water is not None:
        scalars["dhw_carrier_input_kwh"] = hot_water
    if fans:
        scalars["ventilation_fan_electricity_kwh"] = carriers.get("electricity", 0.0)
    return EnergyResult(
        engine="test",
        scalars=scalars,
        hourly={},
        units={},
        diagnostics={"floor_areas": AREAS},
        artifacts={},
        delivered_by_carrier=carriers,
    )


def test_district_heated_flats_count_hot_water_through_the_heating_system():
    # (0.7 * (9000 + 2500) + 1.8 * 1000) / 100 = 98.5; Stockholm (Fgeo 1.0) multi-family C <= 98, D <= 112.
    rated = result({"district_heat": 9000.0, "electricity": 1000.0}).energy_class(
        "multi_family", municipality_code="0180"
    )
    assert rated["etal_kwh_m2"] == pytest.approx(98.5)
    assert (
        rated["letter"] == "D"
        and rated["category"] == "multi_family"
        and rated["fgeo"] == 1.0
    )
    assert rated["delivered_kwh"] == {
        "district_heating": 11500.0,
        "electricity": 1000.0,
    }
    assert rated["uses"] == ["space_heating", "hot_water", "fans"]
    assert rated["not_counted"] == ["comfort_cooling", "common_area_lighting"]
    assert rated["assumptions"] == [HOT_WATER_ASSUMPTION]
    assert "same system and carrier as space heating" in HOT_WATER_ASSUMPTION
    assert rated["atemp_m2"] == 100.0 and rated["area_basis"] == "load_reference"
    assert "BFS2026-10" in rated["source"]


def test_heat_pump_house_puts_hot_water_on_electricity_and_uses_the_small_house_band():
    # (1.8 * (4000 + 1000)) / 100 = 90; small house under 130 m2 uses Atemp band 90-130: A <= 86, B <= 110.
    rated = result({"electricity": 4000.0}, hot_water=1000.0, fans=False).energy_class(
        "single_family", municipality_code="0180"
    )
    assert rated["etal_kwh_m2"] == pytest.approx(90.0)
    assert (rated["category"], rated["letter"]) == ("small_house_90_to_130", "B")
    assert rated["uses"] == ["space_heating", "hot_water"]


def test_fuel_must_be_named_renewable_or_fossil():
    burner = result({"fuel": 10000.0}, fans=False)
    with pytest.raises(ValueError, match="fuel="):
        burner.energy_class("office", municipality_code="0180")
    renewable = burner.energy_class(
        "office", municipality_code="0180", fuel="renewable"
    )
    fossil = burner.energy_class("office", municipality_code="0180", fuel="fossil")
    assert renewable["etal_kwh_m2"] == pytest.approx(0.6 * 12500 / 100)
    assert fossil["etal_kwh_m2"] == pytest.approx(1.8 * 12500 / 100)


def test_results_without_hot_water_or_areas_are_refused():
    with pytest.raises(ValueError, match="hot-water"):
        result({"district_heat": 1.0}, hot_water=None).energy_class(
            "school", municipality_code="0180"
        )
    bare = EnergyResult(
        engine="test",
        scalars={},
        hourly={},
        units={},
        diagnostics={},
        artifacts={},
        delivered_by_carrier={"district_heat": 1.0},
    )
    with pytest.raises(ValueError, match="reference area"):
        bare.energy_class("school", municipality_code="0180")
