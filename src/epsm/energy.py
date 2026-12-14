"""Common result boundary for both thermal engines.

The first harmonised delivery boundary is space heating plus ventilation fans.
DHW, cooling and plug loads remain separate thermal/electrical outputs and are
never silently included in that boundary. Whole-building assessment therefore
requires a separately implemented delivery boundary.
"""

import json
import math
from pathlib import Path

from epsm_core.runner import SimulationError

from .results import EnergyResult


class SimulationTimeoutError(SimulationError):
    """EnergyPlus ran past its time limit and was stopped.

    A timeout says how long the computer took, not that the building is wrong, so it
    gets its own error. It is a Core ``SimulationError``, so existing handlers still
    catch it.

    Attributes
    ----------
    timeout_seconds : float or None
        The limit the run was given.
    elapsed_seconds : float
        Wall-clock time from the start of the energy calculation until it stopped.
    directory : pathlib.Path
        Run directory with the retained diagnostics.
    """

    def __init__(self, message, *, timeout_seconds, elapsed_seconds, directory, code):
        self.timeout_seconds = timeout_seconds
        self.elapsed_seconds = elapsed_seconds
        self.directory = Path(directory)
        super().__init__(message, code=code)


def timeout_from(error, directory, elapsed_seconds):
    """Return a ``SimulationTimeoutError`` when a failed run stopped at its time limit.

    Core writes ``failure: "timeout"`` with the limit to ``diagnostics.json`` in the run
    directory (or an attempt directory below it). Any other failure returns None, and
    the caller re-raises the original error.
    """
    if not isinstance(error, SimulationError):
        return None
    for path in sorted(Path(directory).rglob("diagnostics.json")):
        try:
            diagnostics = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if diagnostics.get("failure") == "timeout":
            limit = diagnostics.get("timeout_seconds")
            return SimulationTimeoutError(
                f"EnergyPlus stopped at its {limit} s time limit after {elapsed_seconds:.0f} s; "
                f"pass a larger timeout_seconds or inspect diagnostics at {path.parent}",
                timeout_seconds=limit,
                elapsed_seconds=elapsed_seconds,
                directory=path.parent,
                code=getattr(error, "code", None),
            )
    return None


def run_times(result, *, wall_seconds):
    """Wall-clock and engine times of one energy calculation, in seconds.

    ``wall_seconds`` is measured by the caller around the engine call. Compile and
    simulation times come from the engine's scalars when it reports them (EnergyPlus
    does; RC does not), otherwise None.
    """
    scalars = getattr(result, "scalars", None) or {}
    return {
        "wall_seconds": wall_seconds,
        "compile_seconds": scalars.get("compile_seconds"),
        "simulation_seconds": scalars.get("simulation_seconds"),
    }


def _input_identity(spec):
    """Identity of the resolved physical inputs supplied to an engine."""
    return {
        "physical_inputs_sha256": spec.physical_hash(),
        "weather_sha256": spec.climate.weather_sha256,
        "calendar_year": spec.climate.calendar_year,
    }


def _check_identity(diagnostics, expected):
    for field, value in expected.items():
        if field in diagnostics and diagnostics[field] != value:
            raise ValueError(
                f"Energy result {field} conflicts with captured simulation inputs"
            )


def floor_areas(spec):
    """The two floor areas of a building model, in m2, side by side.

    ``reference_m2`` is the load-reference area: EPC Atemp on the record route, or the
    caller's ``load_reference_area_m2``. Internal gains, ventilation and per-m² results
    use it. ``model_m2`` is the conditioned floor area of the geometry, measured on the
    outer outline, so it is normally larger than Atemp, which is measured inside the
    outer walls. ``reference_basis`` says which one per-m² values use: ``"load_reference"``,
    or ``"model_geometry"`` when no reference area was given.
    """
    model = spec.geometry.conditioned_floor_area_m2
    reference = spec.load_reference_area_m2
    return {
        "reference_m2": reference if reference else model,
        "model_m2": model,
        "reference_to_model_ratio": (reference / model) if reference else 1.0,
        "reference_basis": "load_reference" if reference else "model_geometry",
    }


def cached_energy_matches(spec, energy, *, engine):
    """Require captured input identity before reusing a normalized calculation.

    Legacy entries without the evidence must be recomputed. Conflicting
    evidence is an error, never overwritten with the requested inputs.
    """
    if energy.get("engine") != engine:
        raise ValueError("Cached energy engine conflicts with requested engine")
    diagnostics = energy.get("diagnostics", {})
    expected = _input_identity(spec)
    _check_identity(diagnostics, expected)
    return all(field in diagnostics for field in expected)


def normalize_energy(spec, result, *, engine, state_id=None):
    """Bind engine output to its actual resolved inputs without inventing a run ID."""
    diagnostics = dict(result.diagnostics)
    captured = _input_identity(spec)
    if state_id is not None:
        captured["building_snapshot_id"] = state_id
    _check_identity(diagnostics, captured)
    diagnostics.update(captured)
    diagnostics["floor_areas"] = floor_areas(spec)
    scalars = dict(result.scalars)
    requirements, carriers = [], {}
    delivery = spec.delivery.heating
    if delivery is None:
        requirements.append(
            "Explicit space-heating delivery and fan accounting are required"
        )
    else:
        carrier = {
            "electric_direct": "electricity",
            "heat_pump": "electricity",
            "district_heat": "district_heat",
            "fuel": "fuel",
        }[delivery.carrier]
        amount = scalars.get("space_heating_carrier_input_kwh")
        if amount is None or not math.isfinite(amount) or amount < 0:
            requirements.append("Space-heating carrier input is missing or invalid")
        else:
            carriers[carrier] = amount
        if spec.airflow.topology != "S":
            fan = scalars.get("ventilation_fan_electricity_kwh")
            if fan is None or not math.isfinite(fan) or fan < 0:
                requirements.append("Ventilation fan electricity is missing or invalid")
            else:
                carriers["electricity"] = carriers.get("electricity", 0) + fan
    time_axis = [] if result.time_axis is None else [str(x) for x in result.time_axis]
    return EnergyResult(
        engine=engine,
        scalars=scalars,
        hourly=result.hourly,
        units=result.units,
        diagnostics=diagnostics,
        artifacts=result.artifacts,
        delivered_by_carrier=carriers,
        requirements=requirements,
        time_axis=time_axis,
        annual=len(time_axis) == spec.climate.hours_in_year,
        run_id=result.run_id,
    )
