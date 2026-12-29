"""Results of ``evaluate``: one row per building, package and stage.

Every row carries its values, what they cover, what was assumed and a provenance
identity. A value that could not be calculated is None in the rows, blank in
exports and shown as a dash in tables. It is never zero.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from collections.abc import Sequence
from copy import deepcopy
from html import escape
from pathlib import Path, PurePosixPath, PureWindowsPath

__all__ = ["PortfolioResults", "Table", "COLUMNS", "LIMITS"]

#: Column order of the flat table, with the unit or meaning of each column.
COLUMNS = {
    "building": "Building identifier",
    "package": "Package name; 'Baseline' is the existing building",
    "package_id": "Catalogue name of a ready-made package, such as windows_ftx",
    "stage": "0 for the baseline, then 1, 2, ... in the order the stages are carried out",
    "stage_name": "Name of the package applied in this stage",
    "year": "Calendar year of the stage (start of the period when undated)",
    "status": "complete, incomplete, not applicable, not ready or failed",
    "measures": "Measure IDs applied in this stage, including companions",
    "engine": "Energy engine: epsm_rc or energyplus",
    "use": "How the building is used: normal (Sveby normal use) or measured (observed use of the stock)",
    "heating_setpoint_c": "Heating setpoint of the main use, averaged over the year, °C",
    "energy_boundary": "End uses the delivered energy covers",
    "reference_area_m2": "Floor area the per-m² values use (Atemp where known)",
    "delivered_kwh": "Delivered energy per year, kWh",
    "delivered_kwh_m2": "Delivered energy per year and m² of reference area",
    "delivered_by_carrier": "Delivered energy per year by carrier, kWh",
    "district_heat_kwh": "District heat delivered per year, kWh",
    "electricity_kwh": "Electricity delivered per year, fans included, kWh",
    "fuel_kwh": "Fuel delivered per year, kWh",
    "space_heating_kwh": "Delivered energy per year for space heating alone, without fans, kWh",
    "heating_kwh_m2": "Heating per year and m² to compare between buildings and with energy declarations: space heating and the next column",
    "heating_added_kwh_m2": "Part of heating_kwh_m2 added for window airing and hot-water circulation, which are not simulated",
    "energy_saving_kwh": "Baseline delivered energy minus this state's, kWh per year",
    "carbon_a1_a5_kgco2e": "Production, transport and installation of the work so far",
    "carbon_b4_kgco2e": "Replacements of that work within the period",
    "carbon_b6_kgco2e": "Operational energy over the period",
    "carbon_c_kgco2e": "Removal and waste treatment of what the work took out",
    "carbon_total_kgco2e": "Sum of the parts above; blank when any part is incomplete",
    "carbon_saving_kgco2e": "Baseline total minus this row's total",
    "carbon_payback_years": "Years until energy savings repay the renovation and replacement carbon",
    "investment": "Cost of the stages so far",
    "energy_cost_per_year": "Cost of delivered energy per year",
    "investment_present_value": "Present value of the investment in the stages so far",
    "energy_present_value": "Present value of delivered energy over the period",
    "replacement_present_value": "Present value of replacements within the period",
    "residual_value": "Value the work still has at the end of the period, as present value",
    "global_cost": "Present value of investment, energy and replacements, less residual value",
    "cost_payback_years": "Years until energy cost savings repay the investment",
    "currency": "Currency of the cost columns",
    "coverage_energy": "covered, incomplete or excluded",
    "coverage_carbon_a1_a5": "covered, incomplete or excluded",
    "coverage_carbon_b4": "covered, incomplete or excluded",
    "coverage_carbon_b6": "covered, incomplete or excluded",
    "coverage_carbon_c": "covered, incomplete or excluded",
    "coverage_investment": "covered, incomplete or excluded",
    "coverage_energy_cost": "covered, incomplete or excluded",
    "coverage_replacement_cost": "covered, incomplete or excluded",
    "missing": "Why a value is missing, one reason per entry",
    "not_applicable": "Measures skipped because they do not fit the building, with the reason",
    "assumptions": "Assumptions behind the row: building inputs, engine settings, timing",
    "limits": "Known limits that apply to the row, explained in docs/validation.md",
    "provenance_id": "Identity of the inputs: building states, energy runs, settings, versions",
    "evaluation_id": "Saved energy evaluation of this state",
}
#: Known limits a row can carry: what each means, and the table views it concerns.
LIMITS = {
    "one-year Kiva ground": (
        "EnergyPlus heating is about 3 % high on average (0 to 7 %): the Kiva ground "
        "has not settled in a one-year run",
        ("summary", "energy"),
    ),
    "uncalibrated costs": (
        "costs are public example prices and a cost model that is not yet calibrated: "
        "compare packages with them, do not read them as quotes",
        ("summary", "cost"),
    ),
    "proxy climate factors": (
        "some products, such as the heat pump unit, use a proxy climate factor",
        ("summary", "carbon"),
    ),
    "fallback climate factors": (
        "a product's EPD values are not on this machine, so a public fallback factor "
        "is used; fetch them with `epsm-catalogue --epd-fetch all`",
        ("summary", "carbon"),
    ),
}
_LIMITS_SOURCE = "docs/validation.md"
_COVERAGE = tuple(
    name[len("coverage_") :] for name in COLUMNS if name.startswith("coverage_")
)
_VIEWS = {
    "summary": (
        "building",
        "package",
        "stage_name",
        "year",
        "status",
        "delivered_kwh_m2",
        "carbon_total_kgco2e",
        "global_cost",
        "cost_payback_years",
        "coverage",
        "limits",
    ),
    "energy": (
        "building",
        "package",
        "stage_name",
        "year",
        "engine",
        "use",
        "heating_setpoint_c",
        "energy_boundary",
        "delivered_kwh",
        "delivered_kwh_m2",
        "district_heat_kwh",
        "electricity_kwh",
        "fuel_kwh",
        "energy_saving_kwh",
        "coverage_energy",
    ),
    "carbon": (
        "building",
        "package",
        "stage_name",
        "year",
        "carbon_a1_a5_kgco2e",
        "carbon_b4_kgco2e",
        "carbon_b6_kgco2e",
        "carbon_c_kgco2e",
        "carbon_total_kgco2e",
        "carbon_saving_kgco2e",
        "carbon_payback_years",
    ),
    "cost": (
        "building",
        "package",
        "stage_name",
        "year",
        "investment",
        "energy_cost_per_year",
        "investment_present_value",
        "energy_present_value",
        "replacement_present_value",
        "residual_value",
        "global_cost",
        "cost_payback_years",
        "currency",
    ),
    "trust": (
        "building",
        "package",
        "stage_name",
        "status",
        "coverage",
        "limits",
        "missing",
        "not_applicable",
        "assumptions",
        "provenance_id",
    ),
}
#: Columns of the ``"epc"`` view: one row per building, all energy per m² and year.
EPC_COLUMNS = {
    "building": "Building identifier",
    "reference_area_m2": COLUMNS["reference_area_m2"],
    "declared_heating_kwh_m2": "Measured heating in the energy declaration, without hot water",
    "simulated_heating_kwh_m2": "Simulated heating to compare: the next three columns together",
    "difference_percent": "Simulated minus declared, as a share of declared",
    "space_heating_kwh_m2": "Simulated space heating, as delivered energy",
    "window_airing_kwh_m2": "Added for airing through windows, which is not simulated",
    "hot_water_circulation_kwh_m2": "Added for hot-water circulation losses, which are not simulated",
    "declared_hot_water_kwh_m2": "Hot water in the declaration; not part of the comparison",
    "declared_period": "Twelve months the declaration was measured over",
    "use": COLUMNS["use"],
    "heating_setpoint_c": COLUMNS["heating_setpoint_c"],
    "not_compared": "Why there is no difference to show",
}
#: Columns of the ``"epc"`` view that are printed. Its rows hold all of EPC_COLUMNS.
_EPC_SHOWN = (
    "building",
    "reference_area_m2",
    "declared_heating_kwh_m2",
    "simulated_heating_kwh_m2",
    "difference_percent",
    "use",
    "not_compared",
)
#: Above this difference the ``"epc"`` view names renovation as a possible reason.
FAR_ABOVE_PERCENT = 20
#: Values that the grouped summary shows per m²: energy per year, the rest per period.
_GROUP_VALUES = {
    "delivered_kwh_m2": "delivered_kwh",
    "space_heating_kwh_m2": "space_heating_kwh",
    "carbon_total_kgco2e_m2": "carbon_total_kgco2e",
    "global_cost_m2": "global_cost",
}
_WITHOUT_GROUP = "Buildings without a group, not included: {}."


def _per_m2(column):
    def value(row):
        total, area = row[column], row["reference_area_m2"]
        return None if total is None or not area else total / area

    return value


#: What ``savings`` compares, by name and unit, with the value per m² of one row.
_SAVINGS = {
    ("heating", "kwh_m2"): lambda row: row.get("heating_kwh_m2"),
    ("carbon", "kgco2e_m2"): _per_m2("carbon_total_kgco2e"),
    ("cost", "m2"): _per_m2("global_cost"),
}
_PLOTS = {
    "epc": "Heating, kWh/m² per year",
    "carbon": "Climate impact over the period, kg CO2e/m²",
    "cost": "Global cost over the period, {currency}/m²",
    "energy": "Delivered energy, kWh/m² per year",
}
_GROUP_COLUMNS = (
    "group",
    "package",
    "stage_name",
    "year",
    "buildings",
    "reference_area_m2",
    *_GROUP_VALUES,
)
_EPC_GROUP_COLUMNS = (
    "group",
    "buildings",
    "reference_area_m2",
    "declared_heating_kwh_m2",
    "simulated_heating_kwh_m2",
    "difference_percent",
    "declared_hot_water_kwh_m2",
)
_PARTS = (
    ("carbon_a1_a5_kgco2e", "A1–A5 production and installation", "#E69F00"),
    ("carbon_b4_kgco2e", "B4 replacements", "#CC79A7"),
    ("carbon_b6_kgco2e", "B6 operational energy", "#0072B2"),
    ("carbon_c_kgco2e", "C removal and waste", "#56B4E9"),
)
_COST_PARTS = (
    ("investment_present_value", "Investment", "#E69F00"),
    ("energy_present_value", "Energy", "#0072B2"),
    ("replacement_present_value", "Replacements", "#009E73"),
)
_MISSING_COLOUR = "#6B7280"


def _shareable(value):
    """Settings without folder names: a file is named, not where it is kept."""
    if isinstance(value, dict):
        return {key: _shareable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_shareable(item) for item in value]
    if isinstance(value, Path) or (
        isinstance(value, str)
        and (PurePosixPath(value).is_absolute() or PureWindowsPath(value).drive)
    ):
        return PureWindowsPath(value).name
    return value


def _weighted(rows, value, area="reference_area_m2"):
    """Mean of a per-m² value, weighted by floor area; None when a row lacks either."""
    pairs = [(value(row), row[area]) for row in rows]
    if not pairs or any(v is None or not a for v, a in pairs):
        return None
    return sum(v * a for v, a in pairs) / sum(a for _, a in pairs)


def _flat(row):
    """One row as plain export values: text for lists, one column per coverage part."""
    flat = {}
    for name in COLUMNS:
        if name.startswith("coverage_"):
            flat[name] = row["coverage"].get(name[len("coverage_") :])
        elif name in {"missing", "not_applicable", "assumptions", "measures"}:
            flat[name] = "; ".join(row[name])
        elif name == "limits":
            flat[name] = "; ".join(row.get("limits", ()))
        elif name == "delivered_by_carrier":
            value = row[name]
            flat[name] = None if value is None else json.dumps(value, sort_keys=True)
        else:
            flat[name] = row.get(name)  # rows saved before a column was added lack it
    return flat


def _coverage_text(coverage):
    if not coverage:
        return "none"
    gaps = [part for part in _COVERAGE if coverage.get(part) == "incomplete"]
    excluded = [part for part in _COVERAGE if coverage.get(part) == "excluded"]
    if not gaps:
        return "complete" + (f" (excludes {', '.join(excluded)})" if excluded else "")
    return "incomplete: " + ", ".join(gaps)


def _text(value):
    if value is None or value == "":
        return "–"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.1f}"
    if isinstance(value, (tuple, list)):
        return "; ".join(map(str, value)) or "–"
    if isinstance(value, dict):
        return ", ".join(f"{k}: {_text(v)}" for k, v in value.items()) or "–"
    return str(value)


def _pandas():
    try:
        import pandas
    except ImportError as error:
        raise ImportError(
            "to_dataframe() needs pandas: pip install pandas. "
            "table() and export() work without it."
        ) from error
    return pandas


class Table(list):
    """Rows of a results view: a list of dicts that prints as a table.

    ``columns`` gives the column order. In a notebook the table renders as
    HTML; ``print(table)`` gives aligned text. Missing values show as a dash.
    ``heading`` lines are printed above the table, such as how many buildings
    were left out. ``notes`` are printed under it, such as the known limits of
    the rows shown. ``table["column"]`` gives one column as a pandas Series, so
    ``table["column"].mean()`` works, and ``to_dataframe()`` gives all of them.
    """

    def __init__(self, rows, columns, notes=(), heading=()):
        super().__init__(rows)
        self.columns = tuple(columns)
        self.notes = tuple(notes)
        self.heading = tuple(heading)

    def to_dataframe(self):
        """Return every value of the rows as a pandas DataFrame.

        Values are not rounded, and columns the printed table leaves out are
        included. Lists are joined with ``"; "``. Needs pandas.
        """
        pandas = _pandas()
        return pandas.DataFrame(
            [
                {
                    name: "; ".join(map(str, value))
                    if isinstance(value, (tuple, list))
                    else value
                    for name, value in row.items()
                }
                for row in self
            ],
            columns=list(self[0]) if self else list(self.columns),
        )

    def __getitem__(self, key):
        """A row by number, or a whole column by name as a pandas Series."""
        if isinstance(key, str):
            if self and key not in self[0]:
                raise KeyError(
                    f"No column {key!r}; choose from {', '.join(map(str, self[0]))}"
                )
            return self.to_dataframe()[key]
        return super().__getitem__(key)

    def _cells(self):
        return [[_text(row.get(column)) for column in self.columns] for row in self]

    def __repr__(self):
        cells = self._cells()
        widths = [
            min(
                40,
                max(len(column), *(len(line[i]) for line in cells))
                if cells
                else len(column),
            )
            for i, column in enumerate(self.columns)
        ]

        def fit(value, width):
            return value if len(value) <= width else value[: width - 1] + "…"

        def line(values):
            return "  ".join(
                fit(v, w).ljust(w) for v, w in zip(values, widths)
            ).rstrip()

        return "\n".join(
            [
                *self.heading,
                line(self.columns),
                line(["-" * w for w in widths]),
                *map(line, cells),
                *self.notes,
            ]
        )

    def _repr_html_(self):
        head = "".join(f"<th>{escape(column)}</th>" for column in self.columns)
        body = "".join(
            "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in line) + "</tr>"
            for line in self._cells()
        )
        heading = "".join(f"<p>{escape(note)}</p>" for note in self.heading)
        notes = "".join(f"<p>{escape(note)}</p>" for note in self.notes)
        return f"{heading}<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>{notes}"


class PortfolioResults(Sequence):
    """Energy, climate impact and cost per building, package and stage.

    Returned by ``Portfolio.evaluate`` and ``Building.evaluate``. The first row of
    each building is its baseline. A staged package has one row per stage: row
    *k* is the pathway with stages 1 to *k* carried out.

    Notes
    -----
    Rows are plain dictionaries with the columns listed in
    ``epsm.portfolio_results.COLUMNS``. A value that could not be calculated is
    None, with the reason in ``missing`` and the affected part marked
    ``incomplete`` in ``coverage``. Climate impacts are kg CO2e over the
    assessment period; energy is per year. The baseline row of a building with an
    energy declaration also has ``epc``, the values behind ``table("epc")``.

    Examples
    --------
    >>> results = PortfolioResults([])
    >>> results
    PortfolioResults(0 rows; evaluate a Portfolio to fill it)
    """

    def __init__(self, rows, *, settings=None, directory=None):
        self._rows = tuple(deepcopy(dict(row)) for row in rows)
        self._settings = deepcopy(dict(settings or {}))
        self._directory = None if directory is None else Path(directory)

    def __len__(self):
        return len(self._rows)

    def __getitem__(self, index):
        return deepcopy(self._rows[index])

    @property
    def rows(self):
        """Independent copies of every row, in evaluation order."""
        return [deepcopy(row) for row in self._rows]

    @property
    def settings(self):
        """Engine, period, discount rate, currency and weather used by every row."""
        return deepcopy(self._settings)

    @property
    def directory(self):
        """Folder with the saved energy runs, or None for results read from a file."""
        return self._directory

    @property
    def buildings(self):
        """Building identifiers, in evaluation order."""
        return tuple(dict.fromkeys(row["building"] for row in self._rows))

    @property
    def packages(self):
        """Package names, in evaluation order, without the baseline."""
        return tuple(
            dict.fromkeys(row["package"] for row in self._rows if row["stage"])
        )

    def filter(self, *, building=None, package=None, status=None, group=None):
        """Return the rows of one building, group, package or status as new results.

        Parameters
        ----------
        building, package, status : str, optional
            Keep rows with this building identifier, package name or status. A
            ready-made package can also be named by its catalogue name, such as
            ``"windows_ftx"``.
        group : str, optional
            Keep the buildings of this group from ``Portfolio.from_stock(groups=...)``.

        Raises
        ------
        ValueError
            The building, package or group is not in these results. The message lists
            the ones that are.
        """
        if self._rows:
            package = self._package_name(package)
            if building is not None and building not in self.buildings:
                raise ValueError(
                    f"No building {building!r} in these results; choose from "
                    + ", ".join(self.buildings)
                )
        members = None
        if group is not None:
            groups = self._groups(True)
            members = {name for name, found in groups.items() if found == group}
            if not members:
                raise ValueError(
                    f"No group {group!r} in these results; choose from "
                    + ", ".join(dict.fromkeys(groups.values()))
                )
        chosen = [
            row
            for row in self._rows
            if (building is None or row["building"] == building)
            and (members is None or row["building"] in members)
            and (package is None or row["package"] == package)
            and (status is None or row["status"] == status)
        ]
        return PortfolioResults(
            chosen, settings=self._settings, directory=self._directory
        )

    def _package_name(self, package):
        """The name rows use for a package given by name or catalogue id."""
        names = tuple(dict.fromkeys(row["package"] for row in self._rows))
        if package is None or package in names:
            return package
        from epsm_data.renovation.packages import load_packages

        titles = {p.package_id: p.name for p in load_packages()}
        if titles.get(package) in names:
            return titles[package]
        raise ValueError(
            f"No package {package!r} in these results; choose from {', '.join(names)}"
        )

    def table(self, view="summary", *, groups=None):
        """Return rows as a table that prints in a notebook or a terminal.

        Parameters
        ----------
        view : {'summary', 'energy', 'carbon', 'cost', 'trust', 'epc', 'all'}, optional
            Which columns to show. ``'summary'`` has the headline value of each
            kind and one coverage column. ``'trust'`` lists coverage, missing
            information, skipped measures, assumptions and the provenance
            identity. ``'all'`` has every column of the export. ``'epc'``
            compares each baseline's heating with the building's own energy
            declaration, with one row per building from ``Portfolio.from_stock``;
            ``epsm.portfolio_results.EPC_COLUMNS`` explains its columns. The
            printed table shows the main ones and each row holds them all.
        groups : True or mapping of str to str, optional
            One row per group instead of per building, with means weighted by
            floor area, for ``'summary'`` and ``'epc'``. ``True`` uses the groups
            given to ``Portfolio.from_stock(groups=...)``. A mapping or pandas
            Series gives others by building name: ``{"House A": "1960s blocks"}``.
            Buildings without a group are left out, and a line above the table
            counts them.

        Returns
        -------
        Table
            A list of dictionaries with a ``columns`` order. Missing values are
            None and print as a dash.
        """
        if groups is not None:
            return self._grouped_table(view, groups)
        if view == "all":
            return Table(
                [_flat(row) for row in self._rows],
                COLUMNS,
                self._notes(view),
                self._left_out(),
            )
        if view == "epc":
            return self._epc_table()
        if view not in _VIEWS:
            raise ValueError(
                f"view is one of {', '.join([*_VIEWS, 'epc', 'all'])}; got {view!r}"
            )
        columns = _VIEWS[view]
        rows = []
        for row in self._rows:
            flat = _flat(row)
            flat["coverage"] = _coverage_text(row["coverage"])
            for name in ("missing", "not_applicable", "assumptions"):
                flat[name] = row[name]
            flat["limits"] = row.get("limits", ())
            rows.append({column: flat[column] for column in columns})
        return Table(rows, columns, self._notes(view), self._left_out())

    def _epc_table(self):
        """One row per baseline: declared heating beside the simulated value to match."""
        rows = []
        for row in self._rows:
            if row["stage"]:
                continue
            found = row.get("epc")
            if found is None:
                reason = (
                    "no energy declaration is stored with this building"
                    if row["delivered_kwh"] is not None
                    else f"the baseline is {row['status']}"
                )
                found = {"not_compared": (reason,)}
            values = {**row, **found, "not_compared": tuple(found["not_compared"])}
            rows.append({name: values.get(name) for name in EPC_COLUMNS})
        return Table(
            rows,
            _EPC_SHOWN,
            ("", *self._epc_notes(rows)),
            (*self._left_out(), *self._normal_use(rows)),
        )

    @staticmethod
    def _normal_use(rows):
        """A line for each comparison of normal use with a declaration of actual use."""
        compared = [r for r in rows if r["difference_percent"] is not None]
        normal = sum(r["use"] == "normal" for r in compared)
        if not normal:
            return ()
        return (
            (
                f"{normal} of {len(compared)} compared buildings are simulated with Sveby "
                "normal use, not actual use."
            ),
        )

    @staticmethod
    def _epc_notes(rows):
        notes = []
        compared = [r for r in rows if r["difference_percent"] is not None]
        if any(r["window_airing_kwh_m2"] is not None for r in rows):
            notes.append(
                "Simulated heating includes sourced values for window airing and "
                "hot-water circulation, which a declaration's heating includes and the "
                "simulation does not."
            )
        if any(r["window_airing_kwh_m2"] is None for r in compared):
            notes.append(
                "A dash for airing and circulation means that none is added: epsm_data "
                "applies them to multi-family buildings only."
            )
        if compared:
            notes.append(
                "Weather is not corrected: declared heating is for the period shown, "
                "simulated heating for the year of the weather file."
            )
        if any(r["use"] == "normal" for r in compared):
            notes.append(
                "Buildings marked normal are simulated with Sveby normal use, but a "
                "declaration reflects actual use. Build the portfolio with "
                "use='measured' to compare them; types without measured values stay "
                "at normal."
            )
        above = [
            row["building"]
            for row in compared
            if row["difference_percent"] > FAR_ABOVE_PERCENT
        ]
        if above:
            more = f" and {len(above) - 3} more" if len(above) > 3 else ""
            notes.append(
                f"Simulated more than {FAR_ABOVE_PERCENT} % above the declaration: "
                f"{', '.join(above[:3])}{more}. One possible reason is a renovation "
                "since construction, which an archetype does not include."
            )
        if rows:
            hidden = [name for name in EPC_COLUMNS if name not in _EPC_SHOWN]
            notes.append(f"Each row also holds {', '.join(hidden)}.")
        return notes

    def _grouped_table(self, view, groups):
        """One row per group, with means weighted by floor area."""
        if view not in ("summary", "epc"):
            raise ValueError(f"groups work with 'summary' and 'epc'; got {view!r}")
        groups = self._groups(groups)
        order = tuple(dict.fromkeys(groups.values()))
        outside = len(self.buildings) - len(groups)
        heading = list(self._left_out())
        if outside:
            heading.append(_WITHOUT_GROUP.format(outside))
        means = "Means are weighted by reference floor area."
        if view == "epc":
            table = self._epc_table()
            heading += self._normal_use([r for r in table if r["building"] in groups])
            rows = []
            for group in order:
                members = [r for r in table if groups.get(r["building"]) == group]
                used = [r for r in members if r["difference_percent"] is not None]
                declared, simulated = (
                    _weighted(used, lambda row, name=name: row[name])
                    for name in ("declared_heating_kwh_m2", "simulated_heating_kwh_m2")
                )
                rows.append(
                    dict(
                        group=group,
                        buildings=f"{len(used)} of {len(members)}",
                        reference_area_m2=sum(r["reference_area_m2"] for r in used)
                        if used
                        else None,
                        declared_heating_kwh_m2=declared,
                        simulated_heating_kwh_m2=simulated,
                        difference_percent=100 * (simulated / declared - 1)
                        if declared and simulated is not None
                        else None,
                        declared_hot_water_kwh_m2=_weighted(
                            used, lambda row: row["declared_hot_water_kwh_m2"]
                        ),
                    )
                )
            note = f"{means} Buildings that can't be compared are not in them."
            return Table(rows, _EPC_GROUP_COLUMNS, ("", note), heading)
        # A building without a simulated baseline is out of every row of its group,
        # so the packages of a group always cover the same buildings.
        ready = self._simulated()
        found = {}
        for row in self._rows:
            group = groups.get(row["building"])
            if group is not None:
                key = (group, row["package"], row["stage"])
                found.setdefault(key, []).append(row)
        rows = []
        for (group, package, _), members in sorted(
            found.items(), key=lambda item: order.index(item[0][0])
        ):
            used = [row for row in members if row["building"] in ready]
            rows.append(
                dict(
                    group=group,
                    package=package,
                    stage_name=members[0]["stage_name"],
                    year=members[0]["year"],
                    buildings=f"{len(used)} of {len(members)}",
                    reference_area_m2=sum(r["reference_area_m2"] or 0 for r in used)
                    or None,
                    **{
                        column: _weighted(
                            used,
                            _per_m2(total),
                        )
                        for column, total in _GROUP_VALUES.items()
                    },
                )
            )
        note = (
            f"{means} Delivered energy includes fans, space heating does not. "
            "Carbon and cost cover the whole period. A dash means that at "
            "least one building of the group has no complete value."
        )
        return Table(rows, _GROUP_COLUMNS, ("", note, *self._notes(view)), heading)

    def _groups(self, groups):
        """Group names by building, from the study or given for one call."""
        if groups is True:
            stored = self._settings.get("groups")
            if not stored:
                raise ValueError(
                    "groups=True needs groups from Portfolio.from_stock(groups=...); "
                    "or pass them here: groups={'House A': '1960s blocks'}"
                )
            return {name: stored[name] for name in self.buildings if name in stored}
        groups = {str(name): str(group) for name, group in dict(groups).items()}
        unknown = [name for name in groups if name not in self.buildings]
        if unknown:
            # The names given may be Database identifiers, so they are not repeated.
            raise ValueError(
                f"groups has {len(unknown)} names that are not buildings in these "
                f"results; use the names shown here: {', '.join(self.buildings)}. "
                "Groups by Database identifier go in Portfolio.from_stock(groups=...)"
            )
        return groups

    def _simulated(self):
        """Buildings with a simulated baseline."""
        return {
            row["building"]
            for row in self._rows
            if not row["stage"] and row["delivered_kwh"] is not None
        }

    def savings(self, groups=None):
        """What each package saves against the existing building, per m².

        Parameters
        ----------
        groups : True or mapping of str to str, optional
            One row per group instead of per building, as in ``table``.

        Returns
        -------
        Table
            One row per building or group and package. Heating is per year.
            Climate impact and cost are totals over the period, and cost is the
            global cost: investment, energy and replacements. Each has the saving
            per m² of floor area and in percent of the existing building. A
            negative saving is an increase. A value that is not complete, for
            example because a price is missing, shows as a dash and never as zero.

        Notes
        -----
        Heating is ``heating_kwh_m2``: the energy bought for space heating, with
        window airing and hot-water circulation added for the buildings that
        ``table("epc")`` adds them for. It is the same for every package, so the
        packages compare with each other and with energy declarations. It is not the
        heat demand. A heat pump package therefore sets electricity against, for
        example, district heat, and the heat pump is assumed to cover the
        circulation losses too, at the same seasonal COP.

        Examples
        --------
        >>> results = portfolio.evaluate(["envelope", "deep"])   # doctest: +SKIP
        >>> savings = results.savings()                          # doctest: +SKIP
        >>> savings["heating_saving_percent"].mean()             # doctest: +SKIP
        """
        if groups is None:
            unit, members = "building", {name: name for name in self.buildings}
        else:
            unit, members = "group", self._groups(groups)
        ready = self._simulated()
        found = {}
        for row in self._rows:
            if row["building"] in members:
                key = (members[row["building"]], row["package"], row["stage"])
                found.setdefault(key, []).append(row)
        base = {row["building"]: row for row in self._rows if not row["stage"]}
        staged = any(row["stage"] > 1 for row in self._rows)
        order = tuple(dict.fromkeys(members.values()))
        rows = []
        for (name, package, stage), all_rows in sorted(
            found.items(), key=lambda item: order.index(item[0][0])
        ):
            if not stage:
                continue
            used = [row for row in all_rows if row["building"] in ready]
            before = [base[row["building"]] for row in used]
            values = {
                unit: name,
                **(
                    {}
                    if groups is None
                    else {"buildings": f"{len(used)} of {len(all_rows)}"}
                ),
                "package": package,
                **({"stage_name": all_rows[0]["stage_name"]} if staged else {}),
            }
            for title, value in _SAVINGS.items():
                old, new = _weighted(before, value), _weighted(used, value)
                saving = None if old is None or new is None else old - new
                quantity, unit_name = title
                values[f"{quantity}_saving_{unit_name}"] = saving
                values[f"{quantity}_saving_percent"] = (
                    100 * saving / old if saving is not None and old else None
                )
            rows.append(values)
        heading = list(self._left_out())
        outside = len(self.buildings) - len(members)
        if outside:
            heading.append(_WITHOUT_GROUP.format(outside))
        currency = self._settings.get("currency", "SEK")
        years = self._settings.get("period_years")
        notes = [
            "Compared with the existing building. A negative saving is an increase.",
            self._heating_note(members),
            f"Climate impact and cost ({currency}, investment included) are for the "
            f"whole period{f' of {years} years' if years else ''}.",
        ]
        if any(value is None for row in rows for value in row.values()):
            notes.append(
                "A dash means that a value is not complete. .table('trust') gives "
                "the reasons."
            )
        columns = list(rows[0]) if rows else [unit, "package"]
        return Table(rows, columns, ("", *notes, *self._notes("summary")), heading)

    def _heating_note(self, buildings):
        """What heating_kwh_m2 covers for the named buildings."""
        base = [r for r in self._rows if not r["stage"] and r["building"] in buildings]
        added = sum(bool(row.get("heating_added_kwh_m2")) for row in base)
        text = (
            "Heating is the energy bought for space heating, not the heat demand (for a "
            "heat pump, its electricity)"
        )
        if not added:
            return f"{text}, without window airing and hot-water circulation."
        return (
            f"{text}. Window airing and hot-water circulation are added for "
            f"{added} of {len(base)} buildings, the same way for every package."
        )

    def compare(self, first, second, *, package=None, groups=True):
        """Compare the heating of one building or group with another.

        To see what a package saves in the same building or group, use
        ``savings()``.

        Parameters
        ----------
        first, second : str
            Names of two buildings or groups. The difference is ``first``
            against ``second``.
        package : str, optional
            Simulate ``first`` with this package and ``second`` as it is, for
            example to set a planned renovation beside similar houses that are not
            renovated. Without it, both are the existing buildings.
        groups : True or mapping of str to str, optional
            Where group names come from, as in ``table``. By default the groups
            given to ``Portfolio.from_stock(groups=...)``.

        Returns
        -------
        Table
            One row for simulated and one for declared heating, per m² and year,
            with the difference in kWh/m² and in percent. Both include window
            airing and hot-water circulation where ``table("epc")`` adds them.

        Examples
        --------
        >>> results.compare("House A", "1960s blocks")            # doctest: +SKIP
        >>> results.compare("House A", "House B", package="deep") # doctest: +SKIP
        """
        if groups is True and not self._settings.get("groups"):
            members = {}
        else:
            members = self._groups(groups)
        package = self._package_name(package)
        ready, last = self._simulated(), {}
        for row in self._rows:  # the last stage of a staged package is its result
            last[row["building"], row["package"]] = row
        declared = {
            row["building"]: row
            for row in self._epc_table()
            if row["declared_heating_kwh_m2"] is not None
            and row["difference_percent"] is not None
        }
        names = [str(first), str(second)]
        if names[0] == names[1]:
            raise ValueError("compare needs two different buildings or groups")
        found, notes, compared = [], [], []
        for position, name in enumerate(names):
            if name in self.buildings:
                chosen = [name]
            else:
                chosen = [b for b, group in members.items() if group == name]
            if not chosen:
                choices = (*self.buildings, *dict.fromkeys(members.values()))
                raise ValueError(
                    f"No building or group {name!r} in these results; choose from "
                    + ", ".join(choices)
                )
            compared += chosen
            usable = [b for b in chosen if b in ready]
            state = package if package and not position else "Baseline"
            simulated = [last[b, state] for b in usable]
            known = [declared[b] for b in chosen if b in declared]
            found.append(
                (
                    _weighted(simulated, lambda row: row.get("heating_kwh_m2")),
                    _weighted(known, lambda row: row["declared_heating_kwh_m2"]),
                )
            )
            for left, text in (
                ([b for b in chosen if b not in ready], "not simulated"),
                (
                    [b for b in chosen if b not in declared],
                    "without a declaration to compare",
                ),
            ):
                if left:
                    more = f" and {len(left) - 3} more" if len(left) > 3 else ""
                    notes.append(f"{name}, {text}: {', '.join(left[:3])}{more}.")
        rows = []
        for label, a, b in zip(("simulated", "declared"), *found):
            both = a is not None and b is not None
            rows.append(
                {
                    "heating_kwh_m2": label,
                    names[0]: a,
                    names[1]: b,
                    "difference": a - b if both else None,
                    "difference_percent": 100 * (a / b - 1) if both and b else None,
                }
            )
        notes.insert(0, self._heating_note(compared))
        if package:
            notes.insert(
                0,
                f"Simulated: {names[0]} with {package}, {names[1]} as it is. Declared: "
                "both as they were when their declarations were made.",
            )
        if len(compared) > 2:
            notes.append("Group values are means weighted by reference floor area.")
        columns = (
            "heating_kwh_m2",
            *names,
            "difference",
            "difference_percent",
        )
        return Table(rows, columns, ("", *notes))

    def _left_out(self):
        """Lines above a table when some buildings have no results."""
        skipped = self._settings.get("skipped") or ()
        empty = [
            row["building"]
            for row in self._rows
            if not row["stage"] and row["status"] in ("not ready", "failed")
        ]
        if not skipped and not empty:
            return ()
        total = len(self.buildings) + len(skipped)
        lines = [f"{total - len(skipped) - len(empty)} of {total} buildings simulated."]
        for names, text in (
            (empty, "Not ready or failed: {}. .table('trust') gives the reasons."),
            (
                [item["building"] for item in skipped],
                "Left out by from_stock: {}. portfolio.skipped gives the reasons.",
            ),
        ):
            if names:
                more = f" and {len(names) - 3} more" if len(names) > 3 else ""
                lines.append(text.format(", ".join(names[:3]) + more))
        return tuple(lines)

    @property
    def limits(self):
        """Known limits that apply to at least one row, each with what it means.

        A limit is a documented weakness of a result that is otherwise
        complete, such as costs from a cost model that is not yet calibrated.
        Each row lists its own in the ``limits`` column. ``docs/validation.md``
        gives the evidence.

        Examples
        --------
        >>> PortfolioResults([]).limits
        {}
        """
        present = {name for row in self._rows for name in row.get("limits", ())}
        return {name: text for name, (text, _) in LIMITS.items() if name in present}

    def _notes(self, view):
        """Lines under a table: the limits of its rows that concern the view."""
        shown = [
            f"  {name}: {text}."
            for name, text in self.limits.items()
            if view in ("all", "trust") or view in LIMITS[name][1]
        ]
        limits = ("", f"Known limits (see {_LIMITS_SOURCE}):", *shown) if shown else ()
        return (*self._skipped_notes(), *limits)

    @property
    def measures_left_out(self):
        """Measures a package left out because they did not fit the building.

        One entry per building, package and measure, with the reason. Such a row
        can still be ``complete``: it describes the package without that measure,
        so compare packages across buildings with this in mind.

        Examples
        --------
        >>> PortfolioResults([]).measures_left_out
        ()
        """
        found = {}
        for row in self._rows:
            if row["status"] == "not applicable":
                continue
            for reason in row.get("not_applicable", ()):
                found[(row["building"], row["package"], reason)] = None
        return tuple(found)

    def _skipped_notes(self, most=8):
        """Lines under a table that name the measures left out of a package."""
        skipped = self.measures_left_out
        if not skipped:
            return ()
        by_reason = {}
        for building, package, reason in skipped:
            by_reason.setdefault((package, reason), []).append(building)
        lines = []
        for (package, reason), buildings in by_reason.items():
            names = ", ".join(dict.fromkeys(buildings))
            lines.append(f"  {package}, on {names}: {reason}.")
        more = len(lines) - most
        if more > 0:
            lines = [*lines[:most], f"  ... and {more} more; see .measures_left_out."]
        return (
            "",
            "Measures left out because they do not fit the building (the rest of the "
            "package was applied):",
            *lines,
        )

    def to_dataframe(self):
        """Return every column as a pandas DataFrame, one row per result row.

        Lists are joined with ``"; "`` and coverage has one column per part, as
        in ``export``. Missing values are NaN or None. Needs pandas.
        """
        pandas = _pandas()
        return pandas.DataFrame(
            [_flat(row) for row in self._rows], columns=list(COLUMNS)
        )

    def export(self, path, *, overwrite=False):
        """Write every row to a CSV, Excel or JSON file.

        Parameters
        ----------
        path : str or pathlib.Path
            Destination ending in ``.csv``, ``.xlsx`` or ``.json``, relative to
            the working directory. Its folder must exist.
        overwrite : bool, optional
            Replace an existing file. False by default: an existing file is
            refused and left unchanged.

        Returns
        -------
        pathlib.Path
            The absolute path written.

        Notes
        -----
        The file is written completely before it appears at ``path``. CSV is
        UTF-8 with one header row. Excel has a ``results`` sheet, a ``columns``
        sheet explaining each column and a ``settings`` sheet, and an ``epc``
        sheet when buildings have energy declarations; it needs openpyxl. JSON keeps the nested rows and the settings. Missing values
        are empty cells, never zero. The settings name the weather file without
        its folder.
        """
        path = Path(path).resolve()
        kind = path.suffix.lower()
        if kind not in {".csv", ".xlsx", ".json"}:
            raise ValueError("export path must end in .csv, .xlsx or .json")
        if not path.parent.is_dir():
            raise FileNotFoundError(f"Folder does not exist: {path.parent}")
        if path.exists() and not overwrite:
            raise FileExistsError(f"{path} exists; pass overwrite=True to replace it")
        handle, name = tempfile.mkstemp(
            dir=path.parent, prefix=path.name, suffix=".part"
        )
        os.close(handle)
        temporary = Path(name)
        try:
            if kind == ".csv":
                with temporary.open("w", newline="", encoding="utf-8") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(COLUMNS))
                    writer.writeheader()
                    writer.writerows(_flat(row) for row in self._rows)
            elif kind == ".json":
                temporary.write_text(
                    json.dumps(
                        {
                            "format": "epsm-portfolio-results-1",
                            "settings": _shareable(self._settings),
                            "columns": COLUMNS,
                            "rows": self._rows,
                        },
                        indent=2,
                        allow_nan=False,
                        default=list,
                    ),
                    encoding="utf-8",
                )
            else:
                self._write_excel(temporary)
            if overwrite:
                os.replace(temporary, path)
            else:
                os.link(temporary, path)  # fails if another writer created the file
                temporary.unlink()
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        return path

    def _write_excel(self, path):
        try:
            from openpyxl import Workbook
        except ImportError as error:
            raise ImportError(
                "Excel export needs openpyxl: pip install openpyxl. CSV export works without it."
            ) from error
        book = Workbook()
        sheet = book.active
        sheet.title = "results"
        sheet.append(list(COLUMNS))
        for row in self._rows:
            sheet.append(list(_flat(row).values()))
        sheet.freeze_panes = "A2"
        columns = book.create_sheet("columns")
        columns.append(["column", "meaning"])
        for name, meaning in COLUMNS.items():
            columns.append([name, meaning])
        settings = book.create_sheet("settings")
        settings.append(["setting", "value"])
        for name, value in _shareable(self._settings).items():
            settings.append(
                [
                    name,
                    value
                    if isinstance(value, (str, int, float, type(None)))
                    else json.dumps(value, sort_keys=True, default=str),
                ]
            )
        if any(row.get("epc") for row in self._rows):
            sheet = book.create_sheet("epc")
            sheet.append(list(EPC_COLUMNS))
            for row in self._epc_table():
                sheet.append(
                    [
                        "; ".join(value) if isinstance(value, tuple) else value
                        for value in row.values()
                    ]
                )
            for name, meaning in EPC_COLUMNS.items():
                if name not in COLUMNS:
                    columns.append([f"{name} (epc sheet)", meaning])
        with path.open("wb") as stream:
            book.save(stream)

    def plot(self, kind="carbon", *, ax=None):
        """Compare the baseline and every package, one panel per building.

        Parameters
        ----------
        kind : {'carbon', 'cost', 'energy', 'epc'}, optional
            ``'carbon'`` stacks climate impact over the period by life-cycle
            part. ``'cost'`` stacks the present value of investment, energy and
            replacements, with residual value below zero and a line at the
            global cost. ``'energy'``
            shows delivered energy per year. ``'epc'`` puts each baseline's
            heating beside its energy declaration, all buildings in one panel.
            All are per m² of each building's reference area, so buildings of
            different size compare.
        ax : matplotlib.axes.Axes, optional
            Draw into this axis. Only for results of a single building.

        Returns
        -------
        matplotlib.figure.Figure
            The figure; nothing is shown or saved. Buildings share the value
            axis, so panels compare directly.

        Notes
        -----
        A value that could not be calculated has no bar and is labelled with
        its status; it is never drawn as zero. For carbon, a row with an
        incomplete total shows the parts that are known, hatched and labelled.
        Global matplotlib settings are not changed. Needs matplotlib.
        """
        if kind not in _PLOTS:
            raise ValueError(f"kind is one of {', '.join(_PLOTS)}; got {kind!r}")
        if not self._rows:
            raise ValueError("There are no rows to plot")
        try:
            import matplotlib
            from matplotlib import pyplot
        except ImportError as error:
            raise ImportError(
                "plot() needs matplotlib: pip install 'epsm[examples]'"
            ) from error
        if kind == "epc":
            return self._plot_epc(ax)
        buildings = self.buildings
        if ax is not None and len(buildings) != 1:
            raise ValueError(
                "ax can only be used with results of one building; use filter()"
            )
        with matplotlib.rc_context(
            {"axes.spines.top": False, "axes.spines.right": False}
        ):
            if ax is None:
                figure, axes = pyplot.subplots(
                    1,
                    len(buildings),
                    sharey=True,
                    squeeze=False,
                    figsize=(max(4.5, 3.6 * len(buildings)), 4.2),
                )
                axes = list(axes[0])
            else:
                figure, axes = ax.figure, [ax]
            for axis, building in zip(axes, buildings):
                self._draw(
                    axis, kind, [r for r in self._rows if r["building"] == building]
                )
                axis.set_title(building, fontsize=10)
            axes[0].set_ylabel(
                _PLOTS[kind].format(currency=self._settings.get("currency", "SEK"))
            )
            top = max(axis.dataLim.y1 for axis in axes)
            bottom = min(0.0, *(axis.dataLim.y0 for axis in axes))
            axes[0].set_ylim(bottom * 1.1, top * 1.2 if top > 0 else 1)
            if kind in ("carbon", "cost"):
                handles, labels = [], []
                for axis in axes:
                    found = axis.get_legend_handles_labels()
                    handles += found[0]
                    labels += found[1]
                unique = dict(zip(labels, handles))
                figure.legend(
                    unique.values(),
                    unique.keys(),
                    loc="lower center",
                    ncol=2,
                    fontsize=8,
                    frameon=False,
                )
                figure.tight_layout(rect=(0, 0.12, 1, 1))
            else:
                figure.tight_layout()
        if ax is None:
            pyplot.close(figure)  # the caller holds the Figure; do not display it twice
        return figure

    def _plot_epc(self, ax=None):
        """Declared and simulated heating as paired bars, one pair per building."""
        import matplotlib
        from matplotlib import pyplot

        table = self._epc_table()
        rows = list(table)
        crowded = len(rows) > 10  # narrow pairs: keep the figure to a page width
        with matplotlib.rc_context(
            {"axes.spines.top": False, "axes.spines.right": False}
        ):
            if ax is None:
                figure, axis = pyplot.subplots(
                    figsize=(min(10, max(4.5, 1.5 + 1.1 * len(rows))), 4.6)
                )
            else:
                figure, axis = ax.figure, ax
            parts = (
                ("space_heating_kwh_m2", "Simulated space heating", "#0072B2"),
                ("window_airing_kwh_m2", "Window airing, added", "#56B4E9"),
                (
                    "hot_water_circulation_kwh_m2",
                    "Hot-water circulation, added",
                    "#E69F00",
                ),
            )
            for x, row in enumerate(rows):
                declared = row["declared_heating_kwh_m2"]
                if declared is not None:
                    axis.bar(
                        x - 0.2, declared, 0.38, color=_MISSING_COLOUR, label="Declared"
                    )
                top = 0.0
                for column, label, colour in parts:
                    value = row[column]
                    if value:
                        axis.bar(
                            x + 0.2, value, 0.38, bottom=top, color=colour, label=label
                        )
                        top += value
                difference = row["difference_percent"]
                axis.annotate(
                    "not compared" if difference is None else f"{difference:+.0f} %",
                    (x, max(top, declared or 0.0)),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    rotation=90 if crowded else 0,
                    color=_MISSING_COLOUR,
                )
            axis.set_xticks(range(len(rows)))
            if crowded:
                axis.set_xticklabels(
                    [row["building"] for row in rows], rotation=90, fontsize=9
                )
            else:
                axis.set_xticklabels(
                    [row["building"] for row in rows],
                    rotation=35,
                    ha="right",
                    fontsize=8,
                )
            axis.set_ylabel(_PLOTS["epc"])
            axis.margins(y=0.45 if crowded else 0.12)
            warning = self._normal_use(rows)
            if warning:
                axis.set_title(warning[0], fontsize=8, loc="left", wrap=True)
            axis.grid(axis="y", color="#E5E7EB", linewidth=0.8)
            axis.set_axisbelow(True)
            handles, labels = axis.get_legend_handles_labels()
            unique = dict(zip(labels, handles))
            if ax is None:
                figure.legend(
                    unique.values(),
                    unique.keys(),
                    loc="lower center",
                    ncol=2,
                    fontsize=8,
                    frameon=False,
                )
                figure.tight_layout(rect=(0, 0.12, 1, 1))
                pyplot.close(figure)
            else:
                axis.legend(unique.values(), unique.keys(), fontsize=8, frameon=False)
        return figure

    @staticmethod
    def _draw(axis, kind, rows):
        labels = [
            row["package"]
            if row["stage"] == 0
            else f"{row['package']}\n{row['year']}: {row['stage_name']}"
            if row["stage_name"] != row["package"]
            else row["package"]
            for row in rows
        ]
        positions = range(len(rows))
        for x, row in zip(positions, rows):
            area = row["reference_area_m2"]
            top = 0.0
            if kind in ("carbon", "cost"):
                total = "carbon_total_kgco2e" if kind == "carbon" else "global_cost"
                complete = row[total] is not None
                for column, label, colour in (
                    _PARTS if kind == "carbon" else _COST_PARTS
                ):
                    value = row[column]
                    if not value or not area:
                        continue
                    axis.bar(
                        x,
                        value / area,
                        bottom=top,
                        color=colour,
                        label=label,
                        hatch=None if complete else "///",
                        alpha=1.0 if complete else 0.45,
                        edgecolor="white",
                    )
                    top += value / area
                residual = row["residual_value"] if kind == "cost" else None
                if residual and area:
                    # Residual value lowers the global cost, so it hangs below zero.
                    axis.bar(
                        x,
                        -residual / area,
                        color="white",
                        edgecolor=_MISSING_COLOUR,
                        hatch="...",
                        label="Residual value (subtracted)",
                    )
                if kind == "cost" and complete and area and row["stage"]:
                    axis.plot(
                        [x - 0.4, x + 0.4],
                        [row["global_cost"] / area] * 2,
                        color="black",
                        linewidth=1.5,
                        label="Global cost",
                    )
                note = None if complete and area else row["status"]
            else:
                value = row["delivered_kwh_m2"]
                if value is not None:
                    axis.bar(
                        x, value, color="#0072B2" if row["stage"] else _MISSING_COLOUR
                    )
                top = value or 0.0
                note = None if value is not None else row["status"]
            if note:
                axis.annotate(
                    note,
                    (x, top),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7,
                    color=_MISSING_COLOUR,
                )
        axis.set_xticks(list(positions))
        axis.set_xticklabels(labels, rotation=35, ha="right", fontsize=8)
        axis.grid(axis="y", color="#E5E7EB", linewidth=0.8)
        axis.set_axisbelow(True)

    def __repr__(self):
        if not self._rows:
            return "PortfolioResults(0 rows; evaluate a Portfolio to fill it)"
        incomplete = sum(row["status"] != "complete" for row in self._rows)
        state = f", {incomplete} not complete" if incomplete else ""
        left_out = self.measures_left_out
        if left_out:
            rows = len({(building, package) for building, package, _ in left_out})
            state += f", {rows} with a measure left out (see .measures_left_out)"
        if self.limits:
            state += f", known limits: {', '.join(self.limits)}"
        hint = "try .table('trust')" if incomplete else "try .plot('carbon')"
        return (
            f"PortfolioResults({len(self.buildings)} buildings × {len(self.packages)} "
            f"packages, {len(self._rows)} rows{state}; try .table(), {hint[4:]} "
            "or .export('results.xlsx'))"
        )
