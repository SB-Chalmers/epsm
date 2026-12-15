"""Immutable saved evaluations and a stable collection for a Building."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from pathlib import Path
from uuid import UUID


def json_value(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "value"):
        return value.value
    raise TypeError(f"No portable representation for {type(value).__name__}")


def encode(value):
    return json.dumps(
        value,
        default=json_value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def identity(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


_IMMUTABLE = (str, int, float, bool, type(None))


class _FrozenJSON:
    """Read-only object stored as one canonical JSON text.

    Reading a field decodes the text once per object and keeps the decoded
    values private: an immutable value is returned as it is, any other value
    as a fresh copy decoded from its own cached JSON, so callers can never
    change the stored result. Without this cache every attribute access
    decoded the whole object, hourly arrays included.
    """

    __slots__ = ("_json", "_cache")

    def __setattr__(self, name, value):
        if name == "_json":
            try:
                object.__getattribute__(self, "_json")
            except AttributeError:
                object.__setattr__(self, name, value)
                return
        raise AttributeError("Saved calculation results are read-only")

    def __getstate__(self):
        return {"_json": self._json}

    def __setstate__(self, state):
        object.__setattr__(self, "_json", state["_json"])

    def _fields(self):
        try:
            return object.__getattribute__(self, "_cache")
        except AttributeError:
            cache = (json.loads(self._json), {})
            object.__setattr__(self, "_cache", cache)
            return cache

    def _field(self, name):
        """Return one stored field as a detached value; AttributeError if absent."""
        data, encoded = self._fields()
        if name not in data:
            raise AttributeError(name)
        value = data[name]
        if isinstance(value, _IMMUTABLE):
            return value
        if name not in encoded:
            encoded[name] = json.dumps(value, separators=(",", ":"), allow_nan=False)
        return json.loads(encoded[name])


#: Boverket categories for epsm's building types; other names pass through to epsm_data.
#: How the energy class counts hot water; every energy-class result lists it.
HOT_WATER_ASSUMPTION = (
    "Hot water is assumed to be heated by the same system and carrier as space "
    "heating (district heating, fuel or electricity), with that system's "
    "efficiency. A separate water heater or another carrier is not modelled."
)

_BOVERKET_CATEGORY = {"single_family": "small_house", "school": "education"}


class EnergyResult(_FrozenJSON):
    """Fixed hourly engine output plus explicitly bounded annual carrier totals."""

    __slots__ = ()

    def __init__(
        self,
        *,
        engine,
        scalars,
        hourly,
        units,
        diagnostics,
        artifacts,
        delivered_by_carrier,
        requirements=(),
        boundary="space_heating_and_fans",
        time_axis=(),
        annual=True,
        run_id=None,
    ):
        data = dict(
            engine=engine,
            scalars=scalars,
            hourly=hourly,
            units=units,
            diagnostics=diagnostics,
            artifacts=artifacts,
            delivered_by_carrier=delivered_by_carrier,
            requirements=requirements,
            boundary=boundary,
            time_axis=time_axis,
            annual=annual,
        )
        if run_id is not None:
            data["run_id"] = run_id
        self._json = encode(data)

    def to_dict(self):
        return json.loads(self._json)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return self._field(name)

    @property
    def complete(self):
        return not self.requirements and self.diagnostics.get("accepted", True)

    @property
    def annual_delivered_energy_kwh(self):
        return (
            sum(self.delivered_by_carrier.values())
            if self.complete and self.annual
            else None
        )

    @property
    def floor_areas(self):
        """Reference (Atemp) and model floor areas in m2, or None for older saved results.

        See ``epsm.energy.floor_areas``. Per-m² values use ``reference_m2``.
        """
        return self.diagnostics.get("floor_areas")

    def _per_reference_m2(self, value):
        areas = self.floor_areas
        if value is None or not areas:
            return None
        return value / areas["reference_m2"]

    @property
    def annual_delivered_energy_kwh_m2(self):
        """Annual delivered energy per m² of reference area (EPC Atemp on the record route)."""
        return self._per_reference_m2(self.annual_delivered_energy_kwh)

    @property
    def space_heating_demand_kwh_m2(self):
        """Annual space-heating demand per m² of reference area (EPC Atemp on the record route)."""
        if not self.annual:
            return None
        return self._per_reference_m2(self.scalars.get("space_heating_demand_kwh"))

    def summary(self):
        """Inspect calculation boundaries and completeness without hourly arrays."""
        return dict(
            engine=self.engine,
            complete=self.complete,
            annual=self.annual,
            boundary=self.boundary,
            requirements=self.requirements,
            annual_delivered_energy_kwh=self.annual_delivered_energy_kwh,
            annual_delivered_energy_kwh_m2=self.annual_delivered_energy_kwh_m2,
            space_heating_demand_kwh_m2=self.space_heating_demand_kwh_m2,
            floor_areas=self.floor_areas,
        )

    def energy_class(self, building_type, *, municipality_code, fuel=None):
        """Boverket's energy performance number (Etal) and A to G class for this result.

        Uses the rules in force from 1 October 2026 through epsm_data:
        ``energy_performance_number`` (BFS 2026:9) and ``energy_class``
        (BFS 2026:10). The energy counted is the delivered energy by carrier
        (space heating and ventilation fans) plus the hot-water carrier input
        that Core's delivery step reports, through the same heating system.
        Comfort cooling and common-area lighting are not modelled, so they are
        not counted; ``uses`` and ``not_counted`` say so. The area is the
        result's reference area (Atemp on the record route). The weather is
        the run's weather, which for a class should be a normal year.

        Parameters
        ----------
        building_type : str
            ``single_family``, ``multi_family``, ``office`` or ``school``, or any
            of epsm_data's Boverket categories (``hospital``, ``sports``, ...).
        municipality_code : str
            Four-digit municipality code, for Fgeo (BFS 2026:9, bilaga 3).
        fuel : {"renewable", "fossil"}, optional
            Required when the building buys fuel, because the two are weighted
            0.6 and 1.8.

        Returns
        -------
        dict
            ``etal_kwh_m2``, ``letter``, ``category``, ``fgeo``, ``limits`` (A to F),
            ``delivered_kwh`` by Boverket carrier, ``atemp_m2``, ``uses``,
            ``not_counted``, ``assumptions`` (hot water through the space-heating
            system, see :data:`HOT_WATER_ASSUMPTION`) and ``source``.

        Raises
        ------
        ValueError
            The result is incomplete or not annual, has no reference area or no
            hot-water carrier input, or a selector is unsupported.
        """
        from epsm_data.profiles import energy_class, energy_performance_number

        if self.annual_delivered_energy_kwh is None:
            raise ValueError("The energy class needs a complete annual result")
        areas = self.floor_areas
        if not areas:
            raise ValueError("The energy class needs the result's reference area")
        hot_water = self.scalars.get("dhw_carrier_input_kwh")
        if hot_water is None:
            raise ValueError(
                "The energy class needs hot-water carrier input; run with epsm_core's "
                "delivery step that reports dhw_carrier_input_kwh"
            )
        carriers = dict(self.delivered_by_carrier)
        heating = next(
            (c for c in ("district_heat", "fuel") if c in carriers), "electricity"
        )
        carriers[heating] = carriers.get(heating, 0.0) + hot_water
        names = {"district_heat": "district_heating", "electricity": "electricity"}
        if "fuel" in carriers:
            if fuel not in ("renewable", "fossil"):
                raise ValueError(
                    "This building buys fuel: state fuel='renewable' or 'fossil'"
                )
            names["fuel"] = f"{fuel}_fuel"
        delivered = {names[carrier]: kwh for carrier, kwh in carriers.items()}
        category = _BOVERKET_CATEGORY.get(building_type, building_type)
        atemp = areas["reference_m2"]
        etal = energy_performance_number(delivered, atemp)
        result = energy_class(
            etal, category, municipality_code=municipality_code, atemp_m2=atemp
        )
        return dict(
            etal_kwh_m2=etal,
            letter=result.letter,
            category=result.category,
            fgeo=result.fgeo,
            limits=dict(result.limits),
            delivered_kwh=delivered,
            atemp_m2=atemp,
            area_basis=areas["reference_basis"],
            uses=[
                "space_heating",
                "hot_water",
                *(
                    ["fans"]
                    if "ventilation_fan_electricity_kwh" in self.scalars
                    else []
                ),
            ],
            not_counted=["comfort_cooling", "common_area_lighting"],
            assumptions=[HOT_WATER_ASSUMPTION],
            source=f"{result.source_uri} ({result.source_locator})",
        )

    def __repr__(self):
        hint = "try .summary()" if self.complete else "see .requirements"
        return (
            f"EnergyResult(engine={self.engine[:24]!r}, complete={self.complete}, "
            f"annual={self.annual}; {hint})"
        )


class Evaluation(_FrozenJSON):
    """Self-contained physical inputs, material path, settings and calculation identities."""

    __slots__ = ()

    def __init__(self, **data):
        self._json = encode(data)

    def to_dict(self):
        return json.loads(self._json)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

    def save_bundle(self, directory):
        """Save a new portable bundle with external arrays and retained files.

        Parameters
        ----------
        directory : str or pathlib.Path
            New destination directory, relative to the caller's working directory.
            Existing destinations are refused. The completion manifest is written
            last; failed writes remove this call's incomplete destination.

        Returns
        -------
        pathlib.Path
            Absolute bundle directory. See ``docs/evaluation-bundles.md`` for
            the versioned format; the in-memory evaluation is unchanged.
        """
        from .io import save_evaluation_bundle

        return save_evaluation_bundle(self, directory)

    @classmethod
    def load_bundle(cls, directory):
        """Verify and eagerly load a saved bundle without executing calculations.

        All checksummed paths must remain inside the bundle and contain no
        symbolic links. This restores ordinary immutable JSON-backed results;
        consumers that only need metadata can call ``load_bundle_metadata``.
        """
        from .io import load_evaluation_bundle

        return cls.from_dict(load_evaluation_bundle(directory))

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name in ("energy", "lca"):
            # Both are immutable result objects, so one instance per evaluation
            # is shared instead of being rebuilt on every access.
            data, encoded = self._fields()
            if name not in data:
                raise AttributeError(name)
            key = f"<{name}>"
            if key not in encoded:
                if name == "energy":
                    encoded[key] = EnergyResult.from_dict(data[name])
                else:
                    from epsm_lca import LCAResult

                    encoded[key] = LCAResult.from_dict(data[name])
            return encoded[key]
        return self._field(name)

    def summary(self):
        """Inspect identities, energy boundary and assessment requirements."""
        return dict(
            id=self.id,
            state_id=self.state_id,
            path_id=self.path_id,
            energy_id=self.energy_id,
            lca_id=self.lca_id,
            energy=self.energy.summary(),
            lca=self.lca.to_dict(),
            diagnostics=self.diagnostics,
        )

    def matches(self, building):
        return self.state_id == building.snapshot().sha256

    def annual_energy(self):
        """Supply this saved evaluation's annual energy to a renovation report.

        Returns
        -------
        epsm_lca.AnnualEnergy
            Delivered carrier kWh tied to the saved building state. The source
            names both the evaluation and energy calculation. No simulation or
            file access occurs, and later building edits do not change it.

        Raises
        ------
        ValueError
            Energy is incomplete, does not cover a full year, or the saved
            building identity disagrees with its snapshot.

        Examples
        --------
        After evaluating the baseline and each renovation step, pass
        ``{0: baseline_result.annual_energy(), 1: step_result.annual_energy()}``
        as ``energy`` to ``assess_renovation``. See the renovation notebooks for
        a complete example with an actual annual RC run.
        """
        from epsm_core import BuildingSnapshot
        from epsm_lca import AnnualEnergy

        energy = self.energy
        if not energy.annual:
            raise ValueError("A renovation report requires annual energy")
        if not energy.complete:
            raise ValueError("A renovation report requires complete delivered energy")
        if BuildingSnapshot.from_dict(self.snapshot).sha256 != self.state_id:
            raise ValueError(
                "Saved evaluation state does not match its building snapshot"
            )
        return AnnualEnergy(
            state_id=self.state_id,
            delivered_by_carrier=energy.delivered_by_carrier,
            boundary=energy.boundary,
            source=f"{self.engine} evaluation {self.id}; energy calculation {self.energy_id}",
        )

    def __repr__(self):
        return (
            f"Evaluation(engine={self.engine[:24]!r}, lca={self.lca.status[:24]!r}, "
            f"id={self.id[:12]!r}; try .summary() or .save_bundle(directory))"
        )


#: Columns of ``Results.to_dataframe()`` and ``Results.export()``, with their meaning.
RESULT_COLUMNS = {
    "evaluation": "Order of the evaluation on this building, starting at 1",
    "evaluation_id": "Identity of the evaluation",
    "state_id": "Identity of the building state that was evaluated",
    "engine": "Energy engine: epsm_rc or energyplus",
    "energy_boundary": "End uses the delivered energy covers",
    "reference_area_m2": "Floor area the per-m² values use (Atemp where known)",
    "delivered_energy_kwh": "Delivered energy per year, kWh",
    "delivered_energy_kwh_per_m2": "Delivered energy per year and m² of reference area",
    "space_heating_demand_kwh_per_m2": "Space-heating demand per year and m² of reference area",
    "material_gwp_kgco2e": "Climate impact of materials",
    "operational_gwp_kgco2e": "Climate impact of operational energy over the period",
    "total_gwp_kgco2e": "Material plus operational impact; empty unless both are complete",
    "coverage_energy": "covered or incomplete",
    "coverage_gwp": "covered or incomplete; the reasons are in missing",
    "missing": "Why a value is missing, one reason per entry",
    "provenance_id": "Identity linking the row to its saved evaluation",
}
_SHORT_COLUMNS = (
    "evaluation",
    "engine",
    "delivered_energy_kwh",
    "delivered_energy_kwh_per_m2",
    "total_gwp_kgco2e",
    "coverage_energy",
    "coverage_gwp",
)
_PLOTS = {
    "energy": ("delivered_energy_kwh_per_m2", "Delivered energy, kWh/m² per year"),
    "carbon": ("total_gwp_kgco2e", "Climate impact, kg CO2e"),
}


def _row(order, evaluation):
    energy, lca = evaluation.energy, evaluation.lca
    areas = energy.floor_areas or {}
    return {
        "evaluation": order,
        "evaluation_id": evaluation.id,
        "state_id": evaluation.state_id,
        "engine": evaluation.engine,
        "energy_boundary": energy.boundary,
        "reference_area_m2": areas.get("reference_m2"),
        "delivered_energy_kwh": energy.annual_delivered_energy_kwh,
        "delivered_energy_kwh_per_m2": energy.annual_delivered_energy_kwh_m2,
        "space_heating_demand_kwh_per_m2": energy.space_heating_demand_kwh_m2,
        "material_gwp_kgco2e": lca.material_gwp_kgco2e,
        "operational_gwp_kgco2e": lca.operational_gwp_kgco2e,
        "total_gwp_kgco2e": lca.total_gwp_kgco2e,
        "coverage_energy": "covered" if energy.complete else "incomplete",
        "coverage_gwp": "covered" if lca.status == "complete" else "incomplete",
        "missing": "; ".join((*energy.requirements, *lca.requirements)),
        "provenance_id": evaluation.id,
    }


class Results(Sequence):
    """Append-only evaluation collection; editing a Building never rewrites it.

    ``table()``, ``to_dataframe()``, ``plot()`` and ``export()`` give one row
    per evaluation, following the shared results shape of the EPSM packages.
    """

    def __init__(self):
        self._entries = []

    def __len__(self):
        return len(self._entries)

    def __getitem__(self, index):
        return self._entries[index]

    @property
    def latest(self):
        return self._entries[-1] if self._entries else None

    def for_engine(self, engine):
        return tuple(r for r in self if r.engine == engine)

    def for_current_state(self, building):
        return tuple(r for r in self if r.matches(building))

    def _append(self, result):
        self._entries.append(result)

    def _rows(self):
        return [_row(order, entry) for order, entry in enumerate(self, start=1)]

    def table(self):
        """Return the main columns, one row per evaluation, for reading.

        Returns
        -------
        epsm.portfolio_results.Table
            A list of dictionaries that prints as a table in a notebook or a
            terminal. Missing values are None and print as a dash. No file is
            read or written.
        """
        from .portfolio_results import Table

        return Table(
            [{name: row[name] for name in _SHORT_COLUMNS} for row in self._rows()],
            _SHORT_COLUMNS,
        )

    def to_dataframe(self):
        """Return every column as a pandas DataFrame, one row per evaluation.

        The columns are those of ``RESULT_COLUMNS``. Missing values are NaN or
        None, never zero. Needs pandas.
        """
        try:
            import pandas
        except ImportError as error:
            raise ImportError(
                "to_dataframe() needs pandas: pip install pandas. "
                "table() and export() work without it."
            ) from error
        return pandas.DataFrame(self._rows(), columns=list(RESULT_COLUMNS))

    def export(self, path, *, overwrite=False):
        """Write every row to a CSV, Excel or JSON file.

        Parameters
        ----------
        path : str or pathlib.Path
            Destination ending in ``.csv``, ``.xlsx`` or ``.json``. Its folder
            must exist.
        overwrite : bool, optional
            Replace an existing file. False by default: an existing file is
            refused and left unchanged.

        Returns
        -------
        pathlib.Path
            The absolute path written. See ``epsm.io.write_table`` for the
            file formats. Hourly values are not exported; save those with
            ``Evaluation.save_bundle``.
        """
        from .io import write_table

        return write_table(
            path,
            RESULT_COLUMNS,
            self._rows(),
            overwrite=overwrite,
            document={"format": "epsm-building-results-1"},
        )

    def plot(self, kind="energy", *, ax=None):
        """Draw one bar per evaluation.

        Parameters
        ----------
        kind : {'energy', 'carbon'}, optional
            ``'energy'`` shows delivered energy per m² of reference area and
            year. ``'carbon'`` shows the total climate impact.
        ax : matplotlib.axes.Axes, optional
            Draw into this axis instead of a new figure.

        Returns
        -------
        matplotlib.figure.Figure
            The figure; nothing is shown or saved. An evaluation without the
            value has no bar and is labelled ``incomplete``; it is never drawn
            as zero. Needs Matplotlib.
        """
        if kind not in _PLOTS:
            raise ValueError(f"kind is one of {', '.join(_PLOTS)}; got {kind!r}")
        try:
            from matplotlib.figure import Figure
        except ImportError as error:
            raise ImportError(
                "plot() needs Matplotlib: pip install matplotlib"
            ) from error
        column, label = _PLOTS[kind]
        rows = self._rows()
        if ax is None:
            figure = Figure(figsize=(max(3.0, 1.2 * len(rows) + 1.5), 3.2))
            ax = figure.subplots()
        else:
            figure = ax.figure
        names = [f"{row['evaluation']}: {row['engine']}" for row in rows]
        for position, row in enumerate(rows):
            value = row[column]
            if value is None:
                ax.text(
                    position, 0, "incomplete", ha="center", va="bottom", rotation=90
                )
            else:
                ax.bar(position, value, color="#4c78a8")
        ax.set_xticks(range(len(rows)), names, rotation=30, ha="right")
        ax.set_ylabel(label)
        ax.set_xlim(-0.6, max(len(rows), 1) - 0.4)
        figure.tight_layout()
        return figure

    def __repr__(self):
        if not self._entries:
            return "Results(evaluations=0; run building.evaluate([...]) or building.simulate(weather=...))"
        incomplete = sum(
            not entry.energy.complete or entry.lca.status != "complete"
            for entry in self
        )
        state = f", incomplete={incomplete}" if incomplete else ""
        return (
            f"Results(evaluations={len(self)}{state}; try .table() or .plot('energy'))"
        )
