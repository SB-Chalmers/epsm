"""The ``heating`` override for records without a usable EPC carrier (#139)."""

from types import SimpleNamespace

import pytest
from shapely.geometry import box

pytest.importorskip("epsm_core")
db = pytest.importorskip("epsm_db")

import epsm.record_assembly as lr  # noqa: E402


def _record(year=1968, kind="multi_family"):
    footprint = box(0, 0, 20, 12)
    return db.BuildingRecord(
        "drawn",
        "building-one",
        db.BuildingType(kind),
        footprint,
        facts=dict(
            geometry_status="resolved",
            construction_year=year,
            status_verified=True,
            is_existing=True,
        ),
        components=(
            dict(
                component_id="one",
                geometry_hash="hash",
                geometry=footprint,
                outline_labels=["Fasad"],
            ),
        ),
        heights=(
            dict(
                component_id="one",
                input_geometry_hash="hash",
                height_status="determined",
                roof_form="flat",
                representative_height_m=12,
                eave_height_m=12,
                details={"evidence_resolution": "resolved"},
            ),
        ),
    )


def test_no_epc_and_no_override_keeps_ideal_demand():
    receipt = db.Receipt("test")
    delivery = lr._delivery(_record(), lr.ModelPolicy(), receipt)
    assert delivery.heating is None
    assert any("ideal thermal demand" in note for note in receipt.quality)


@pytest.mark.parametrize(
    "carrier", ["district_heat", "electric_direct", "fuel", "heat_pump"]
)
def test_override_sets_the_carrier(carrier):
    receipt = db.Receipt("test")
    delivery = lr._delivery(_record(), lr.ModelPolicy(), receipt, "SE.02", carrier)
    assert delivery.heating is not None
    assert delivery.heating.carrier == carrier
    assert receipt.identities["heating_carrier_source"] == "caller"
    assert any(
        f"Heating carrier {carrier} supplied by the caller" in note
        for note in receipt.assumptions
    )


def test_override_wins_over_the_epc_and_says_so(monkeypatch):
    monkeypatch.setattr(
        lr,
        "_observed_systems",
        lambda record: SimpleNamespace(heating_carrier="fuel", heat_pump_type=None),
    )
    receipt = db.Receipt("test")
    delivery = lr._delivery(
        _record(), lr.ModelPolicy(), receipt, "SE.02", "district_heat"
    )
    assert delivery.heating.carrier == "district_heat"
    assert any("the EPC reports fuel" in note for note in receipt.assumptions)


def test_override_feeds_the_single_family_later_build_rule():
    receipt = db.Receipt("test")
    out = lr._single_family_later_build(
        _record(2010, "single_family"),
        lr.ModelPolicy(),
        2010,
        "existing",
        {"heating": "heat_pump"},
        receipt,
    )
    assert out is not None
    assert receipt.identities["single_family_later_build"]["carrier"] == "heat_pump"


def test_unknown_carrier_is_refused():
    with pytest.raises(lr.ModelAssemblyError, match="heating must be one of"):
        lr.EPSMBuilding.from_record(
            _record(), weather=None, preflight=False, overrides={"heating": "wood"}
        )


def test_drawn_record_assembles_with_delivery():
    from importlib.resources import files

    pytest.importorskip("epsm_rc")
    weather = files("epsm_rc") / "data/epw/goteborg.epw"
    result, receipt = lr.EPSMBuilding.from_record(
        _record(),
        weather=weather,
        preflight=False,
        overrides={"storeys": 4, "heating": "district_heat"},
    )
    assert result.spec.delivery.heating.carrier == "district_heat"
    building = result.to_building()
    assert building.hvac.delivery.heating.carrier == "district_heat"
    assert receipt.identities["heating_carrier_source"] == "caller"
