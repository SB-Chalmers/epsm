# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""evaluate()'s climate and cost columns against a calculation that shares no code.

``lca_ledger`` recomputes each pathway from Data's raw source files. Every
column must agree: materials, removal, replacements, operation, totals,
savings, payback, investment, present values, residual value and global cost.
The energy per state is taken from the engine as it is; this checks the
assessment, not the energy model.

Set ``EPSM_SAMPLE`` to the published sample zip to run on the real data;
otherwise the offline stand-in of ``test_sample`` is used.
"""

import json
import math
import os
from importlib.resources import files

import pytest

pytest.importorskip("pyproj")
pytest.importorskip("epsm_rc")
pytest.importorskip("epsm_data.lifecycle")

import epsm_lca  # noqa: E402
import lca_ledger  # noqa: E402

import epsm  # noqa: E402

CARBON = {
    "A1-A5": "carbon_a1_a5_kgco2e",
    "C": "carbon_c_kgco2e",
    "B4": "carbon_b4_kgco2e",
    "B6": "carbon_b6_kgco2e",
    "total": "carbon_total_kgco2e",
    "saving": "carbon_saving_kgco2e",
}
COST = (
    "investment",
    "investment_present_value",
    "energy_present_value",
    "replacement_present_value",
    "residual_value",
    "global_cost",
)


@pytest.fixture
def sample(tmp_path_factory, monkeypatch):
    path = os.environ.get("EPSM_SAMPLE")
    if not path:
        import test_sample
        import test_sample_dataset_build as helpers

        path = helpers.build_sample.build(
            helpers.CONFIG,
            tmp_path_factory.mktemp("sample"),
            fetch=helpers.rectangle_response,
            weather=test_sample._weather,
            catalogue_export=helpers.fake_export,
            created="2026-12-14T00:00:00+00:00",
        )
    return epsm.sample(path)


@pytest.fixture
def handed_over(monkeypatch):
    """What evaluate() passes to the LCA for each pathway, in order."""
    calls = []
    assess = epsm_lca.assess_pathway

    def record(final, settings, cost_settings=None, *, energy=None):
        calls.append((final, settings, cost_settings, energy))
        return assess(final, settings, cost_settings, energy=energy)

    monkeypatch.setattr(epsm_lca, "assess_pathway", record)
    return calls


def packages():
    envelope = epsm.RenovationPackage.standard("envelope")
    heat_pump = epsm.RenovationPackage.standard("heat_pump")
    return [
        epsm.RenovationPackage("New windows", ["replace_window.u_0_90"]),
        envelope,
        epsm.StagedPackage(
            "Envelope, then heat pump", [(2027, envelope), (2035, heat_pump)]
        ),
    ]


@pytest.mark.parametrize("scenario", ["constant", "lokal_miljohansyn"])
def test_every_column_matches_the_independent_recomputation(
    sample, handed_over, tmp_path, scenario
):
    portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
    results = portfolio.evaluate(
        packages(),
        period=(2027, 2076),
        engine="rc",
        factors=None if scenario == "constant" else scenario,
        directory=tmp_path,
    )
    reported = results.to_dataframe()
    # A row is incomplete when a measure has no price (the roof board on a flat roof,
    # epsm_data#225). Its carbon is whole, and that is what this test is about.
    assert set(reported["status"]) <= {"complete", "incomplete"}
    for column in ("coverage_carbon_a1_a5", "coverage_carbon_b4", "coverage_carbon_b6"):
        assert set(reported[column]) == {"covered"}, column
    sources = lca_ledger.Sources()
    compared = staged = priced = 0
    for final, settings, cost_settings, energy in handed_over:
        case = lca_ledger.case_from(final, settings, cost_settings, energy, scenario)
        years = [None, *case["stage_years"]]
        for mine in lca_ledger.recompute(sources, case):
            step = mine["step"]
            measures = "; ".join(final.stages[step - 1].measure_ids) if step else ""
            rows = reported[
                (reported["building"] == final.identifier)
                & (reported["stage"] == step)
                & (reported["measures"] == measures)
            ]
            if step:
                rows = rows[rows["year"] == years[step]]
            assert len(rows), (final.identifier, step, measures)
            for _, row in rows.iterrows():
                for name, column in CARBON.items():
                    if name == "saving" and not step:
                        continue
                    assert row[column] == pytest.approx(mine[name], rel=1e-9, abs=1e-6)
                unpriced = "Cost:" in str(row["missing"])
                for name in COST:
                    if unpriced and math.isnan(row[name]):
                        # No total is reported when a measure has no price.
                        continue
                    assert row[name] == pytest.approx(mine[name], rel=1e-9, abs=1e-6)
                priced += bool(step) and not unpriced
                if step:
                    theirs = row["carbon_payback_years"]
                    if mine["carbon_payback_years"] is None:
                        assert theirs is None or math.isnan(theirs)
                    else:
                        assert theirs == pytest.approx(
                            mine["carbon_payback_years"], abs=0.01
                        )
                compared += 1
            staged += step == 2
    assert compared >= 3 * len(sample.buildings)
    assert staged, "no staged pathway reached its second step"
    assert priced >= len(sample.buildings), "too few renovated rows have a whole cost"


def test_boverket_transport_and_waste_values_follow_from_its_own_data():
    """Boverket's A4 and A5.1 follow from the transport legs and waste factor it publishes.

    A4 is the legs' distance x energy use per tonne-km x the fuel's factor, and
    A5.1 is the waste share of (A1-A3 conservative + A4). The published values
    are rounded to three figures.
    """
    database = json.loads(
        (files("epsm_data") / "datasets/sources/boverket.json").read_text("utf-8")
    )
    resources = {str(r["ResourceId"]): r for r in database["Resources"]}

    def per(resource, unit):
        return {
            v["DataModuleCode"]: v["Value"]
            for data in resource["DataItems"]
            if data["PropertyCode"] == "GWP-GHG AR4"
            and data["PropertyUnitCode"] == unit
            for v in data["DataValueItems"]
        }

    transport = waste = 0
    for resource in resources.values():
        values = per(resource, "kg CO2 eq./kg")
        if "A4" not in values:
            continue
        legs = resource.get("TransportItems", [])
        fuels = [
            per(resources[str(leg["FuelTypeResourceId"])], "kg CO2 eq./MJ")
            for leg in legs
        ]
        a4 = sum(
            leg["GenericDistance"]
            * leg["EnergyUseValue"]
            / 1000
            * fuel["A1-A3 Typical"]
            for leg, fuel in zip(legs, fuels)
        )
        assert a4 == pytest.approx(values["A4"], rel=0.006, abs=5e-5)
        transport += 1
        if resource.get("WasteFactor") is not None and "A5.1" in values:
            share = resource["WasteFactor"] - 1
            assert share * (values["A1-A3 Conservative"] + a4) == pytest.approx(
                values["A5.1"], rel=0.006, abs=5e-5
            )
            waste += 1
    assert transport > 150 and waste > 150
