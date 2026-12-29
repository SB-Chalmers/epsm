"""Renovation packages: named sets of measures, applied at once or in calendar years.

A package is data. It names measures from the Data renovation catalogue and makes
no physical choice of its own: Core selects targets and quantities when the package
is applied to a building, and a measure that does not fit that building is marked
not applicable and skipped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import get_close_matches

__all__ = ["RenovationPackage", "StagedPackage", "PackageApplication"]


def _name(value, what):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what} needs a name")
    return value.strip()


def _step(entry):
    """One measure of a package: candidate alternatives, or an authored measure."""
    if isinstance(entry, str):
        entry = (entry,)
    if isinstance(entry, (tuple, list)):
        alternatives = tuple(getattr(item, "candidate_id", item) for item in entry)
        if not alternatives or any(
            not isinstance(item, str) or not item.strip() for item in alternatives
        ):
            raise ValueError(
                "A measure is a catalogue ID or an option from "
                "epsm.renovation_options(), or a list of alternative IDs or options, "
                "such as [attic, roof]"
            )
        if len(set(alternatives)) != len(alternatives):
            raise ValueError(f"Repeated alternative in {list(alternatives)}")
        return alternatives
    if hasattr(entry, "candidate_id"):
        return (entry.candidate_id,)
    if hasattr(entry, "measure_id") and hasattr(entry, "operations"):
        return entry
    raise TypeError(
        "A measure is a catalogue ID, a list of alternative IDs, a catalogue "
        f"candidate or an authored measure, not {type(entry).__name__}"
    )


def _candidates(measures):
    """The options given as objects, also those inside a list of alternatives."""
    for entry in measures:
        for item in entry if isinstance(entry, (tuple, list)) else (entry,):
            if hasattr(item, "candidate_id"):
                yield item


def _label(step):
    return step[0] if isinstance(step, tuple) else step.measure_id


@dataclass(frozen=True)
class PackageApplication:
    """What one package did to one building.

    Attributes
    ----------
    building : epsm.Building or None
        The renovated building, or None when no measure of the package applied.
    applied : tuple of str
        Measure IDs that were applied, in order, including companions Core added
        (sealing after wall insulation or new windows).
    not_applicable : tuple of str
        One sentence per skipped measure: its ID and why it does not fit.
    """

    building: object
    applied: tuple[str, ...] = ()
    not_applicable: tuple[str, ...] = ()

    def __repr__(self):
        skipped = (
            f", {len(self.not_applicable)} not applicable"
            if self.not_applicable
            else ""
        )
        return f"PackageApplication({len(self.applied)} measures applied{skipped})"


@dataclass(frozen=True, init=False)
class RenovationPackage:
    """A named set of renovation measures.

    Parameters
    ----------
    name : str
        Display name, shown in every result row.
    measures : sequence
        Measures in the order they are applied. Each entry is one of:

        - a candidate ID from the Data renovation catalogue, such as
          ``"insulate_wall.stone_wool_100"``;
        - an option from ``epsm.renovation_options()``, picked from the catalogue or
          made from your own layers;
        - a list of alternative IDs or options, preferred first, for measures
          that depend on the building, such as ``[attic, roof]`` for attic
          insulation, or roof boards on a flat roof;
        - an authored ``epsm_data.RenovationMeasure``.
    description : str, optional
        One sentence on what the package does.

    Notes
    -----
    Creating a package reads no catalogue. IDs are checked when the package is
    first evaluated, before any simulation starts. A measure that does not fit a
    building (for example attic insulation on a compact roof) is marked not
    applicable in that building's results and the rest of the package still applies.

    Examples
    --------
    >>> envelope = RenovationPackage(
    ...     "Envelope", ["insulate_wall.stone_wool_100", "replace_window.u_0_90"])
    >>> envelope
    RenovationPackage('Envelope', 2 measures; try building.evaluate([package]))
    >>> RenovationPackage.standard("heat_pump").measure_ids
    ('install_heat_pump.air_water',)
    """

    name: str
    measures: tuple
    description: str = ""
    package_id: str | None = field(default=None, compare=False)
    #: The candidates given as objects, so that your own can join the catalogue.
    candidates: tuple = field(default=(), compare=False, repr=False)

    def __init__(self, name, measures, *, description="", package_id=None):
        if isinstance(measures, str):
            measures = (measures,)
        elif hasattr(measures, "candidate_id") or hasattr(measures, "measure_id"):
            measures = (measures,)
        measures = tuple(measures)
        steps = tuple(_step(entry) for entry in measures)
        if not steps:
            raise ValueError("A package needs at least one measure")
        labels = [_label(step) for step in steps]
        if len(set(labels)) != len(labels):
            raise ValueError("A package cannot repeat a measure")
        object.__setattr__(self, "name", _name(name, "A package"))
        object.__setattr__(self, "measures", steps)
        object.__setattr__(self, "description", str(description))
        object.__setattr__(self, "package_id", package_id)
        object.__setattr__(
            self,
            "candidates",
            tuple(_candidates(measures)),
        )

    @classmethod
    def standard(cls, package_id, *, renovations=None):
        """Load one of Data's ready-made packages.

        Parameters
        ----------
        package_id : str
            ``"envelope"``, ``"windows_ftx"``, ``"deep"`` or ``"heat_pump"``. See
            the Data renovation catalogue for what each one installs.
        renovations : epsm_data.RenovationCatalogue, optional
            A loaded catalogue with your own packages. The packages bundled with
            Data are read otherwise.

        Returns
        -------
        RenovationPackage
            The package with Data's name, description and step alternatives.

        Raises
        ------
        ValueError
            No package has this ID. The message lists the ones that exist.

        Examples
        --------
        >>> RenovationPackage.standard("envelope").name
        'Envelope'
        """
        if renovations is not None:
            available = {p.package_id: p for p in renovations.packages}
        else:
            from epsm_data.renovation.packages import load_packages

            available = {p.package_id: p for p in load_packages()}
        if package_id not in available:
            raise ValueError(
                f"No ready-made package {package_id!r}; choose one of "
                + ", ".join(sorted(available))
            )
        source = available[package_id]
        return cls(
            source.name,
            [step.candidates for step in source.steps],
            description=source.description,
            package_id=source.package_id,
        )

    @property
    def measure_ids(self):
        """The preferred ID of each measure, in order."""
        return tuple(_label(step) for step in self.measures)

    @property
    def stages(self):
        """This package as one undated stage, the shape ``StagedPackage`` shares."""
        return ((None, self),)

    def catalogue(self, renovations):
        """The catalogue with this package's own candidates added, if it has any."""
        own = [c for c in self.candidates if c.candidate_id not in renovations]
        return renovations.with_candidates(*own) if own else renovations

    def check(self, renovations):
        """Raise ValueError when a measure ID is not in the renovation catalogue.

        Parameters
        ----------
        renovations : epsm_data.RenovationCatalogue
            The loaded catalogue the package will be applied with.
        """
        renovations = self.catalogue(renovations)
        known = [candidate.candidate_id for candidate in renovations]
        for step in self.measures:
            for candidate_id in step if isinstance(step, tuple) else ():
                if candidate_id not in renovations:
                    close = get_close_matches(candidate_id, known, n=3)
                    hint = (
                        f"; did you mean {', '.join(close)}?"
                        if close
                        else "; list them with epsm.renovation_options().table()"
                    )
                    raise ValueError(
                        f"Package {self.name!r}: no measure {candidate_id!r} in the "
                        f"renovation catalogue{hint}"
                    )

    def apply(
        self, building, *, renovations, year=None, design_outdoor_temperature_c=None
    ):
        """Apply the measures that fit ``building`` as one renovation step.

        Parameters
        ----------
        building : epsm.Building
            The state before the package. It is not changed.
        renovations : epsm_data.RenovationCatalogue
            Loaded catalogue holding the candidates.
        year : int, optional
            Calendar year of the step, kept on the Core renovation stage.
        design_outdoor_temperature_c : float, optional
            The site's design outdoor temperature in degrees Celsius. Heat-pump
            measures need it to size the unit and are not applicable without it.

        Returns
        -------
        PackageApplication
            The renovated building, the applied measure IDs and one sentence for
            each measure that was skipped.
        """
        from epsm_core.measures import resolve_candidate, resolve_sealing

        self.check(renovations)
        renovations = self.catalogue(renovations)
        geometry, hvac = building.geometry, building.hvac
        topology = (
            geometry.roof_for(geometry.parts[0]).topology
            if geometry is not None
            else None
        )
        heating = None
        if hvac is not None and hvac.delivery is not None and hvac.delivery.heating:
            heating = hvac.delivery.heating.carrier
        context = dict(
            roof_topology=topology,
            ventilation=hvac.airflow.topology if hvac is not None else None,
            heating=heating,
        )
        measures, hosts, dependents, skipped, claimed = [], {}, {}, [], set()
        for step in self.measures:
            if not isinstance(step, tuple):
                measures.append(step)
                continue
            fitting = next(
                (
                    renovations.get(candidate_id)
                    for candidate_id in step
                    if renovations.get(candidate_id).applies_to(
                        building.construction_set, **context
                    )
                ),
                None,
            )
            if fitting is None:
                skipped.append(
                    f"{step[0]}: no alternative fits this building's construction, "
                    f"roof ({topology}), ventilation ({context['ventilation']}) "
                    f"or heating ({heating})"
                )
                continue
            try:
                measure = resolve_candidate(
                    building,
                    fitting,
                    roof_topology=topology,
                    design_outdoor_temperature_c=design_outdoor_temperature_c,
                )
            except ValueError as error:
                skipped.append(f"{fitting.candidate_id}: {error}")
                continue
            if claimed.intersection(measure.target_element_ids):
                skipped.append(
                    f"{fitting.candidate_id}: its elements are already renovated by "
                    "an earlier measure of this package"
                )
                continue
            claimed.update(measure.target_element_ids)
            measures.append(measure)
            for companion in fitting.companion_candidates:
                dependents.setdefault(companion.candidate_id, companion)
                hosts.setdefault(companion.candidate_id, []).append(measure)
        for candidate_id, companion in dependents.items():
            try:
                measures.append(
                    resolve_sealing(building, companion, hosts[candidate_id])
                )
            except ValueError as error:
                skipped.append(f"{candidate_id}: {error}")
        if not measures:
            return PackageApplication(None, (), tuple(skipped))
        try:
            renovated = _renovate(building, measures, year)
        except ValueError as error:
            return PackageApplication(
                None,
                (),
                (*skipped, f"{self.name}: the measures cannot be combined: {error}"),
            )
        return PackageApplication(
            renovated, tuple(renovated.stages[-1].measure_ids), tuple(skipped)
        )

    def __repr__(self):
        count = len(self.measures)
        return (
            f"RenovationPackage({self.name!r}, {count} measure{'s' if count != 1 else ''}"
            "; try building.evaluate([package]))"
        )


def _renovate(building, measures, year):
    """Core's single renovation path, dated when the installed Core supports it."""
    if year is None:
        return building.renovate(*measures)
    try:
        return building.renovate(*measures, year=year)
    except TypeError:  # Core releases before dated renovation states
        return building.renovate(*measures)


@dataclass(frozen=True, init=False)
class StagedPackage:
    """Packages applied in calendar years, one after the other.

    Parameters
    ----------
    name : str
        Display name, shown in every result row.
    stages : sequence of (int, RenovationPackage)
        The calendar year of each stage and the package applied in it, such as
        ``[(2027, envelope), (2035, heat_pump)]``. Years must increase.

    Notes
    -----
    A stage happens at the start of its year. Each stage becomes one dated Core
    renovation state, so the assessment uses the baseline's energy before the
    first stage and each state's energy from its year on. Results have one row
    per stage: row *k* is the pathway with stages 1 to *k* carried out.

    Examples
    --------
    >>> envelope = RenovationPackage.standard("envelope")
    >>> heat_pump = RenovationPackage.standard("heat_pump")
    >>> staged = StagedPackage("Envelope, then heat pump",
    ...                        [(2027, envelope), (2035, heat_pump)])
    >>> staged.years
    (2027, 2035)
    >>> staged
    StagedPackage('Envelope, then heat pump', 2027: Envelope, 2035: Heat pump; try building.evaluate([package]))
    """

    name: str
    stages: tuple

    def __init__(self, name, stages):
        resolved = []
        for entry in stages:
            try:
                year, package = entry
            except (TypeError, ValueError):
                raise ValueError(
                    "Each stage is a (year, package) pair, such as (2027, envelope)"
                ) from None
            if isinstance(year, bool) or not isinstance(year, int):
                raise ValueError(
                    f"A stage year is a whole calendar year such as 2027, not {year!r}"
                )
            if not isinstance(package, RenovationPackage):
                raise TypeError("Each stage needs a RenovationPackage")
            resolved.append((year, package))
        if not resolved:
            raise ValueError("A staged package needs at least one stage")
        years = [year for year, _ in resolved]
        if any(later <= earlier for earlier, later in zip(years, years[1:])):
            raise ValueError(
                f"Stage years must increase; got {', '.join(map(str, years))}"
            )
        object.__setattr__(self, "name", _name(name, "A staged package"))
        object.__setattr__(self, "stages", tuple(resolved))

    @property
    def years(self):
        """The calendar year of each stage."""
        return tuple(year for year, _ in self.stages)

    def check(self, renovations):
        """Raise ValueError when a stage names a measure the catalogue lacks."""
        for _, package in self.stages:
            package.check(renovations)

    def __repr__(self):
        stages = ", ".join(f"{year}: {package.name}" for year, package in self.stages)
        return (
            f"StagedPackage({self.name!r}, {stages}; try building.evaluate([package]))"
        )
