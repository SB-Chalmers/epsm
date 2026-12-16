"""Energy calculations record their run time, and timeouts have their own error."""

import json

import numpy as np
import pytest
from epsm_core.results import SimulationResult
from epsm_core.runner import SimulationError
from test_platform import engine, hourly_axis, reference, weather  # noqa: F401

from epsm.energy import SimulationTimeoutError, run_times, timeout_from


def _timed_out(directory, limit=600):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "diagnostics.json").write_text(
        json.dumps({"accepted": False, "failure": "timeout", "timeout_seconds": limit})
    )
    return SimulationError("EnergyPlus timeout; diagnostics at x", code="E1")


def test_a_timeout_becomes_its_own_error_with_the_limit(tmp_path):
    error = timeout_from(_timed_out(tmp_path / "energy"), tmp_path, 601.5)
    assert isinstance(error, SimulationTimeoutError)
    assert isinstance(error, SimulationError)  # existing handlers still catch it
    assert error.timeout_seconds == 600 and error.elapsed_seconds == 601.5
    assert error.directory == tmp_path / "energy"
    assert "600 s time limit" in str(error)


def test_other_failures_are_not_timeouts(tmp_path):
    (tmp_path / "diagnostics.json").write_text(json.dumps({"failure": "signal"}))
    assert timeout_from(SimulationError("x"), tmp_path, 1.0) is None
    assert timeout_from(ValueError("x"), tmp_path, 1.0) is None


def test_run_times_take_engine_times_when_reported():
    result = SimulationResult(
        "r", {"compile_seconds": 2.0, "simulation_seconds": 30.0}, {}, {}, {}, {}, None
    )
    assert run_times(result, wall_seconds=33.0) == {
        "wall_seconds": 33.0,
        "compile_seconds": 2.0,
        "simulation_seconds": 30.0,
    }
    bare = SimulationResult("r", {}, {}, {}, {}, {}, None)
    assert run_times(bare, wall_seconds=1.0)["simulation_seconds"] is None


def test_evaluation_records_run_times_and_none_when_reused(tmp_path, weather, engine):  # noqa: F811
    building = reference()
    first = building.simulate(engine="epsm_rc", weather=weather, directory=tmp_path)
    times = first.diagnostics["run_times"]
    assert times["wall_seconds"] > 0 and times["simulation_seconds"] is None
    again = building.simulate(engine="epsm_rc", weather=weather, directory=tmp_path)
    assert again.diagnostics["energy_reused"]
    assert again.diagnostics["run_times"]["wall_seconds"] is None


def test_building_timeout_is_reported_and_not_part_of_energy_identity(
    tmp_path,
    weather,  # noqa: F811
    monkeypatch,
):
    import epsm_core.building_adapter

    from epsm import building as module

    identities = []

    def identity(*, engine, weather, **options):  # noqa: F811
        identities.append(options)
        return {"energy": {"engine": engine, "options": options}}

    seen = {}

    def run(building, *, weather, directory, **options):
        seen.update(options)
        raise _timed_out(directory, options["timeout_seconds"])

    monkeypatch.setattr(module, "evaluation_identity", identity)
    monkeypatch.setattr(epsm_core.building_adapter, "run_building", run)
    monkeypatch.setattr(module.Building, "readiness", lambda self, **kw: _Ready())
    with pytest.raises(SimulationTimeoutError) as caught:
        reference().simulate(
            engine="energyplus",
            weather=weather,
            directory=tmp_path,
            timeout_seconds=900,
        )
    assert caught.value.timeout_seconds == 900
    assert seen["timeout_seconds"] == 900
    assert identities == [{}]
    with pytest.raises(ValueError, match="positive"):
        reference().simulate(
            engine="energyplus", weather=weather, directory=tmp_path, timeout_seconds=0
        )
    with pytest.raises(ValueError, match="EnergyPlus engine only"):
        reference().simulate(
            engine="epsm_rc", weather=weather, directory=tmp_path, timeout_seconds=10
        )


class _Ready:
    def require(self):
        return None


def test_record_simulate_adds_wall_time_and_names_timeouts(tmp_path, monkeypatch):
    import epsm_core.runner

    from epsm.record_assembly import EPSMBuilding

    class Runner:
        def __init__(self, energyplus=None):
            pass

        def run(self, spec, directory, **options):
            if options.get("timeout_seconds") == 1:
                raise _timed_out(directory, 1)
            hourly = {"space_heating_demand_kwh": np.ones(8760)}
            return SimulationResult(
                "r", {"simulation_seconds": 3.0}, hourly, {}, {}, {}, hourly_axis(2023)
            )

    monkeypatch.setattr(epsm_core.runner, "EnergyPlusRunner", Runner)
    building = EPSMBuilding(spec=None, type=None, receipt=None)
    result = building.simulate(tmp_path / "ok")
    assert result.scalars["wall_seconds"] >= 0
    assert result.scalars["simulation_seconds"] == 3.0
    with pytest.raises(SimulationTimeoutError, match="1 s time limit"):
        building.simulate(tmp_path / "slow", timeout_seconds=1)
