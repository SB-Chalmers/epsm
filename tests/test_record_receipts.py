"""Record receipts describe the model that runs, and environment problems are named."""

from dataclasses import replace
from importlib.resources import files

import pytest

pytest.importorskip("epsm_core")
db = pytest.importorskip("epsm_db")
from test_archetype_consumers import _legacy_record  # noqa: E402

import epsm  # noqa: E402
import epsm.record_assembly as lr  # noqa: E402


@pytest.fixture
def weather():
    return files("epsm_rc") / "data/epw/goteborg.epw"


def _assemble(weather, kind="multi_family", year=1930, **options):
    record = replace(_legacy_record(year), type=db.BuildingType(kind))
    return lr.EPSMBuilding.from_record(
        record, weather=weather, preflight=False, **options
    )


def test_receipt_names_the_era_default_system_that_runs(weather):
    # SE.01 multi-family with no EPC ventilation: the type default is F, but the
    # era template runs self-draught with no mechanical flow.
    building, receipt = _assemble(weather)
    ventilation = receipt.fields["ventilation"]
    assert building.spec.airflow.topology == "S"
    assert building.spec.airflow.mechanical_vent_l_s_m2 == 0
    assert ventilation["model_value"] == "S"
    assert ventilation["ventilation_source"] == "era_default"
    assert ventilation["type_default"] == "F"
    assert receipt.identities["archetype_assignment"]["ventilation"] is None


def test_receipt_names_the_renovation_package_system(weather):
    building, receipt = _assemble(weather, overrides={"renovation_state": "advanced"})
    assert building.spec.airflow.topology == "FTX"
    assert receipt.fields["ventilation"]["model_value"] == "FTX"
    assert receipt.fields["ventilation"]["ventilation_source"] == "renovation_package"


def test_caller_and_policy_without_templates_keep_their_system(weather):
    _, receipt = _assemble(weather, overrides={"ventilation": "FT"})
    assert receipt.fields["ventilation"]["model_value"] == "FT"
    assert receipt.fields["ventilation"]["ventilation_source"] == "caller"
    assert receipt.identities["archetype_assignment"]["ventilation"] == "FT"
    building, receipt = _assemble(
        weather, policy=lr.ModelPolicy(version="3", catalogue_templates=False)
    )
    assert building.spec.airflow.topology == "F"
    assert receipt.fields["ventilation"]["model_value"] == "F"
    assert receipt.fields["ventilation"]["ventilation_source"] == "type_default"


def test_office_self_draught_rule_is_recorded(weather):
    building, receipt = _assemble(weather, kind="office")
    rule = receipt.identities["airflow_rules"]["office"]
    assert rule["topology"] == "S"
    assert rule["rule"] == "normal_use_flow_in_active_hours"
    assert rule["profile"].startswith("sveby.office")
    # Ventilated only in occupied hours, so the annual mean is well below the active rate.
    assert 0.2 < rule["active_fraction_annual_mean"] < 0.4
    assert rule["natural_exchange_ach_annual_mean"] == pytest.approx(
        rule["natural_exchange_ach_when_active"] * rule["active_fraction_annual_mean"]
    )


def test_mechanical_rule_is_recorded(weather):
    _, receipt = _assemble(weather, kind="office", year=1995)
    rule = receipt.identities["airflow_rules"]["office"]
    assert rule["rule"] == "mechanical_normal_use_flow"
    assert rule["natural_exchange_ach_when_active"] is None
    assert rule["mechanical_vent_l_s_m2"] > 0


def test_missing_energyplus_is_not_a_model_assembly_error(weather, monkeypatch):
    monkeypatch.delenv("ENERGYPLUS_EXE", raising=False)
    monkeypatch.setenv("PATH", "")
    record = _legacy_record()
    with pytest.raises(lr.EnergyPlusUnavailableError, match="ENERGYPLUS_EXE") as caught:
        lr.EPSMBuilding.from_record(record, weather=weather)
    assert not isinstance(caught.value, lr.ModelAssemblyError)
    # A batch stops once instead of failing every building in turn.
    with pytest.raises(lr.EnergyPlusUnavailableError):
        lr.EPSMBuilding.from_records([record, record], weather=weather)
    # Assembly without the compile still works.
    _, receipt = lr.EPSMBuilding.from_record(record, weather=weather, preflight=False)
    assert not receipt.errors


def test_version_matches_installed_metadata():
    from importlib.metadata import version

    assert epsm.__version__ == version("epsm")


def test_old_module_name_is_gone():
    import importlib

    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("epsm.legacy_records")


def test_omitted_window_panes_are_noted_in_the_receipt():
    from types import SimpleNamespace

    receipt = db.Receipt("test")
    report = SimpleNamespace(
        data={
            "facades": [
                {
                    "surface": "a",
                    "facade_id": "f1",
                    "storey": 0,
                    "window_area_m2": 1.2,
                    "requested_window_area_m2": 1.2,
                    "opening_suppression_reason": None,
                },
                {
                    "surface": "b",
                    "facade_id": "f2",
                    "storey": 1,
                    "window_area_m2": 0.9,
                    "requested_window_area_m2": 0.9006,
                    "opening_suppression_reason": "Opening of 5.70e-04 m2 omitted",
                },
            ]
        }
    )
    lr._record_omitted_openings(report, receipt)
    assert [row["surface"] for row in receipt.identities["omitted_openings"]] == ["b"]
    assert any("too small for EnergyPlus" in note for note in receipt.quality)
    clean = db.Receipt("test")
    lr._record_omitted_openings(SimpleNamespace(data={"facades": []}), clean)
    assert "omitted_openings" not in clean.identities and not clean.quality


def test_record_weather_is_read_with_smhi2epw_not_the_database(weather, tmp_path):
    import shutil
    import subprocess
    import sys
    from types import SimpleNamespace

    from epsm_core import Weather

    code = "import sys, epsm.record_assembly; print('epsm_db.weather' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.stdout.strip() == "False", out.stderr
    climate, identity = lr._record_weather(weather, 2023)
    assert identity["calendar_year"] == 2023
    assert identity["sha256"] == climate.weather_sha256
    # An older WeatherReference-like object keeps its year and checksum.
    reference = SimpleNamespace(**identity)
    assert lr._record_weather(reference, 2024)[1] == identity
    # So does Core's Weather, which is what a portfolio holds.
    inspected = Weather.from_epw(weather, calendar_year=2023)
    assert lr._record_weather(inspected, 2024)[1] == identity
    copy = tmp_path / "weather.epw"
    shutil.copyfile(identity["epw_path"], copy)
    stale = SimpleNamespace(epw_path=str(copy), calendar_year=2023, sha256="0" * 64)
    with pytest.raises(ValueError, match="changed since it was referenced"):
        lr._record_weather(stale, 2023)
    copy.write_text("not an epw\n")
    with pytest.raises(ValueError, match="Weather file rejected"):
        lr._record_weather(copy, 2023)


def test_atemp_and_model_area_are_reported_side_by_side(weather):
    # Atemp 90 m2 on a 10 m x 10 m one-storey model: 0.9, within 0.88 ± 15 %.
    building, receipt = _assemble(weather, year=1977)
    areas = receipt.identities["floor_area_reconciliation"]
    assert areas["atemp_m2"] == 90 and areas["model_conditioned_floor_area_m2"] == 100
    assert areas["atemp_to_model_ratio"] == pytest.approx(0.9)
    assert areas["residual_after_net_to_gross"] == pytest.approx(0.9 / 0.88)
    assert areas["storey_sources"] == ["epc"]
    assert areas["likely_reasons"] == [] and not areas["geometry_scaled"]
    assert building.spec.geometry.conditioned_floor_area_m2 == 100  # not shrunk


def test_large_atemp_gap_is_flagged_with_its_likely_cause(weather):
    # No EPC storey count and a 6 m body: two storeys from height, so Atemp 90 m2
    # against 200 m2 of model floor.
    record = replace(_legacy_record(1977), type=db.BuildingType("multi_family"))
    record.heights[0]["representative_height_m"] = 6
    record.heights[0]["eave_height_m"] = 6
    observations = [
        o for o in record.observations if o["source_field"] != "EgenAntalPlan"
    ]
    record = replace(record, observations=tuple(observations))
    _, receipt = lr.EPSMBuilding.from_record(record, weather=weather, preflight=False)
    areas = receipt.identities["floor_area_reconciliation"]
    assert areas["storey_sources"] == ["height"]
    assert areas["atemp_to_model_ratio"] == pytest.approx(0.45)
    assert any("too many" in reason for reason in areas["likely_reasons"])
    assert any("net-to-gross" in note for note in receipt.quality)


def test_energy_intensities_use_the_reference_area():
    from epsm.results import EnergyResult

    result = EnergyResult(
        engine="test",
        scalars={"space_heating_demand_kwh": 9000.0},
        hourly={},
        units={},
        diagnostics={
            "floor_areas": {
                "reference_m2": 90.0,
                "model_m2": 100.0,
                "reference_to_model_ratio": 0.9,
                "reference_basis": "load_reference",
            }
        },
        artifacts={},
        delivered_by_carrier={"district_heat": 9900.0},
    )
    assert result.space_heating_demand_kwh_m2 == pytest.approx(100.0)
    assert result.annual_delivered_energy_kwh_m2 == pytest.approx(110.0)
    assert result.summary()["floor_areas"]["model_m2"] == 100.0
    older = EnergyResult(
        engine="test",
        scalars={},
        hourly={},
        units={},
        diagnostics={},
        artifacts={},
        delivered_by_carrier={},
    )
    assert older.floor_areas is None and older.annual_delivered_energy_kwh_m2 is None
