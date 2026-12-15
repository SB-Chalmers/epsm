"""Stacked use zoning places non-residential uses on the lowest storeys."""

from dataclasses import replace
from importlib.resources import files

import pytest

pytest.importorskip("epsm_core")
db = pytest.importorskip("epsm_db")
from test_archetype_consumers import _legacy_record  # noqa: E402

import epsm.record_assembly as ra  # noqa: E402


@pytest.fixture
def weather():
    return files("epsm_rc") / "data/epw/goteborg.epw"


def _record(epc_shares=None, purposes=(), storeys=3, living=None):
    record = _legacy_record(1977)
    values = {
        "EgenAtemp": 90 * storeys,
        "EgenAntalPlan": storeys,
        "EgenAntalKallarplan": 0,
        "EgenNybyggAr": 1977,
        **(epc_shares or {}),
    }
    observations = tuple(
        dict(
            certificate_id="synthetic-certificate",
            source_field=key,
            raw_values=[str(value)],
            mapping_status="verified",
        )
        for key, value in values.items()
    )
    heights = tuple(
        {**h, "representative_height_m": 3 * storeys, "eave_height_m": 3 * storeys}
        for h in record.heights
    )
    purposes = [dict(p) for p in purposes]
    if living is not None:
        purposes[0]["original_values"] = {"Bostad/totalBoarea": [str(living)]}
    return replace(
        record,
        observations=observations,
        heights=heights,
        facts={**record.facts, "purposes": purposes},
    )


def _assemble(record, weather, zoning):
    return ra.EPSMBuilding.from_record(
        record, weather=weather, preflight=False, policy=ra.ModelPolicy(zoning=zoning)
    )


def _storey_uses(spec):
    return {
        u.zone_name: u.source.rsplit(": ", 1)[1] for u in spec.zone_uses if u.zone_name
    }


def test_blended_stays_the_default(weather):
    record = _record({"EgenAtempBostad": 67, "EgenAtempButik": 33})
    default, _ = ra.EPSMBuilding.from_record(record, weather=weather, preflight=False)
    blended, _ = _assemble(record, weather, "blended")
    assert ra.ModelPolicy().zoning == "blended"
    assert not [u for u in default.spec.zone_uses if u.zone_name]
    assert default.spec.physical_hash() == blended.spec.physical_hash()


def test_epc_shares_put_the_shop_on_the_ground_storey(weather):
    record = _record({"EgenAtempBostad": 67, "EgenAtempButik": 33})
    model, receipt = _assemble(record, weather, "stacked")
    uses = _storey_uses(model.spec)
    assert sorted(uses.values()) == ["residential", "residential", "retail"]
    assert uses[min(uses)] == "retail"
    assert receipt.identities["stacked_zoning"]["rule"] == "EPC heated-area shares"
    shop = next(u for u in model.spec.zone_uses if u.source.endswith("retail"))
    home = next(u for u in model.spec.zone_uses if u.source.endswith("residential"))
    assert shop.use != home.use


def test_register_living_area_sets_the_housing_share(weather):
    record = _record(
        purposes=[
            {"category": "Bostad", "detail": "Flerfamiljshus", "is_main": True},
            {"category": "Verksamhet", "detail": "Kontor", "is_main": False},
        ],
        storeys=4,
        living=264,
    )
    model, receipt = _assemble(record, weather, "stacked")
    uses = _storey_uses(model.spec)
    assert sorted(uses.values()).count("office") == 1
    assert "living area" in receipt.identities["stacked_zoning"]["rule"]


def test_register_without_living_area_uses_the_ground_storey(weather):
    record = _record(
        purposes=[
            {"category": "Bostad", "detail": "Flerfamiljshus", "is_main": True},
            {"category": "Verksamhet", "detail": "Handel", "is_main": False},
        ]
    )
    model, receipt = _assemble(record, weather, "stacked")
    uses = _storey_uses(model.spec)
    assert [uses[k] for k in sorted(uses)] == ["retail", "residential", "residential"]
    assert "ground storey" in receipt.identities["stacked_zoning"]["rule"]


def test_a_single_use_building_is_unchanged(weather):
    record = _record({"EgenAtempBostad": 100})
    stacked, receipt = _assemble(record, weather, "stacked")
    blended, _ = _assemble(record, weather, "blended")
    assert stacked.spec.physical_hash() == blended.spec.physical_hash()
    assert receipt.identities["stacked_zoning"]["rule"].startswith("single use")


def test_unknown_zoning_is_refused(weather):
    with pytest.raises(ValueError, match="zoning"):
        _assemble(_record({"EgenAtempBostad": 100}), weather, "drawn")


@pytest.mark.parametrize(
    "shares,floors,expected",
    [
        (
            {"residential": 0.67, "retail": 0.33},
            3,
            ["retail", "residential", "residential"],
        ),
        ({"residential": 0.9, "retail": 0.1}, 2, ["retail", "residential"]),
        (
            {"residential": None, "office": None, "retail": None},
            4,
            ["retail", "office", "residential", "residential"],
        ),
        ({"residential": 0.5, "office": 0.5}, 1, ["office"]),
        ({"residential": None, "retail": None}, 1, ["residential"]),
    ],
)
def test_storey_stacking(shares, floors, expected):
    plan = ra._stack_storeys(shares, floors)
    assert [plan[i] for i in range(floors)] == expected
