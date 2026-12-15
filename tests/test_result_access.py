"""Saved results stay read-only while field access avoids decoding everything again."""

import pickle

import pytest

from epsm.results import EnergyResult, Evaluation


def _energy():
    return EnergyResult(
        engine="epsm_rc",
        scalars={"space_heating_demand_kwh": 1000.0},
        hourly={"heating_w": [1.0, 2.0, 3.0]},
        units={"heating_w": "W"},
        diagnostics={"accepted": True},
        artifacts={},
        delivered_by_carrier={"district_heat": 1200.0},
    )


def test_fields_are_detached_copies():
    energy = _energy()
    energy.hourly["heating_w"].append(99.0)
    energy.delivered_by_carrier["district_heat"] = 0.0
    assert energy.hourly["heating_w"] == [1.0, 2.0, 3.0]
    assert energy.annual_delivered_energy_kwh == 1200.0
    assert energy.to_dict()["delivered_by_carrier"] == {"district_heat": 1200.0}


def test_results_stay_read_only_and_survive_pickling():
    energy = _energy()
    energy.scalars  # fills the private cache
    with pytest.raises(AttributeError, match="read-only"):
        energy.engine = "energyplus"
    copy = pickle.loads(pickle.dumps(energy))
    assert copy.to_dict() == energy.to_dict()
    with pytest.raises(AttributeError):
        energy.missing_field


def test_evaluation_shares_one_energy_object():
    evaluation = Evaluation(id="e", energy=_energy().to_dict())
    assert evaluation.energy is evaluation.energy
    assert evaluation.energy.to_dict() == _energy().to_dict()
