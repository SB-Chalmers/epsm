"""Both record and catalogue routes use one self-draught natural-exchange rule."""

from dataclasses import replace
from importlib.resources import files

import pytest
from epsm_data import Catalogue
from shapely.geometry import box

from epsm import Building
from epsm._programme_airflow import self_draught_exchange_ach

db = pytest.importorskip("epsm_db")

from test_archetype_consumers import _legacy_record  # noqa: E402

import epsm.record_assembly as lr  # noqa: E402


def test_record_and_catalogue_routes_give_the_same_self_draught_exchange():
    # SE.01 multi-family, 10 m x 10 m, one 3 m storey, Atemp 90 m2: self-draught.
    record = replace(_legacy_record(1930), type=db.BuildingType("multi_family"))
    assembled, _ = lr.EPSMBuilding.from_record(
        record, weather=files("epsm_rc") / "data/epw/goteborg.epw", preflight=False
    )
    catalogue = Building.from_footprint(
        box(0, 0, 10, 10), storeys=1, storey_height_m=3, load_reference_area_m2=90
    )
    catalogue.apply_archetype(
        Catalogue.load().for_year("multi_family", 1930),
        calendar={"calendar_year": 2023},
    )
    assert assembled.spec.airflow.topology == catalogue.hvac.airflow.topology == "S"
    assert catalogue.hvac.airflow.natural_exchange_ach == pytest.approx(
        assembled.spec.airflow.natural_exchange_ach
    )
    # Normal-use flow on the building's own volume, not the template's fixed 0.5 ACH.
    assert catalogue.hvac.airflow.natural_exchange_ach == pytest.approx(
        self_draught_exchange_ach(0.35, 90, 300)
    )


def test_catalogue_route_without_reference_area_keeps_the_template_and_says_so():
    building = Building.from_footprint(box(0, 0, 10, 10), storeys=1, storey_height_m=3)
    report = building.apply_archetype(
        Catalogue.load().for_year("multi_family", 1930),
        calendar={"calendar_year": 2023},
    )
    assert any("Self-draught exchange needs geometry" in a for a in report.assumptions)
