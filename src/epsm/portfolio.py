"""Several buildings with one weather file, checked and evaluated together.

A ``Portfolio`` holds ``epsm.Building`` objects. They can be authored by hand, built
from footprints and Data archetypes, or built from Database records. The two
builders complete what a footprint or a record does not say (window share, heating
system, ground, load reference area) with stated assumptions, which travel with the
building into every result row.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ._defaults import DEFAULT_PERIOD
from .portfolio_results import Table

__all__ = ["Portfolio", "CheckReport", "building_from_archetype"]

#: Share of the outer-outline floor area taken as Atemp when no Atemp is known.
#: The record route reports the same factor (``ModelPolicy.atemp_net_to_gross_area``).
ATEMP_SHARE_OF_OUTLINE = 0.88
#: Storey height assumed for a Database record without one, as on the record route.
TYPICAL_STOREY_HEIGHT_M = 3.0
#: Constant efficiency assumed for a fuel boiler, as on the record route.
FUEL_EFFICIENCY = 0.9
#: Added to the reason a record was skipped by the simple route.
SIMPLE_HINT = "; detail='record' reads more of the record and may build it"
HEATING = ("district_heat", "electric_direct", "fuel", "heat_pump")
VENTILATION = ("S", "F", "FT", "FTX")
#: Options ``from_stock`` takes besides its named ones, for the simple route.
SIMPLE_OPTIONS = ("heating", "ventilation", "climate_zone", "storey_height_m")
CATEGORIES = ("single_family", "multi_family", "school", "office")
#: How buildings are used, by the name of Data's operating standard.
USES = {"normal": "sveby", "measured": "measured"}


def _checked_use(use):
    if use not in USES:
        raise ValueError(
            f"use is 'normal' (Sveby normal use, 21 °C) or 'measured' (observed use of "
            f"the existing stock, to compare with measured energy); got {use!r}"
        )
    return use


def _check_options(options, detail):
    """Refuse a mistyped option once, instead of failing for every record."""
    if detail == "simple":
        valid = (*SIMPLE_OPTIONS, "calendar_year")
    else:
        from .record_assembly import OVERRIDES as valid
    unknown = sorted(set(options) - set(valid))
    if unknown:
        raise TypeError(
            f"from_stock(detail={detail!r}) has no option {', '.join(unknown)}; "
            "choose from use, labels, " + ", ".join(valid)
        )
    for name, choices in (("heating", HEATING), ("ventilation", VENTILATION)):
        if options.get(name) not in (None, *choices):
            raise ValueError(
                f"{name} is one of {', '.join(choices)}; got {options[name]!r}"
            )


def _use_applied(use, category, era):
    """The use a building really runs at, and one sentence that says so.

    Data has adopted measured use for some types only; the others keep normal use.
    """
    if use == "normal":
        return "normal", "Use: Sveby normal use, not measured use"
    from epsm_data.profiles import select_operating_profile

    profile = select_operating_profile(category, standard=USES[use], era=era)
    applied = "measured" if "measured_use" in profile.values else "normal"
    return applied, f"Use: {profile.notes[-1]}"


def _source_summary(record, identifier):
    """What a building keeps of its Database record, including its declared energy."""
    from ._declared_energy import declared_energy

    return dict(
        building_id=identifier,
        dataset_id=getattr(record, "dataset_id", None),
        atemp_m2=record.atemp_m2,
        storeys=record.storeys,
        declared_energy=declared_energy(record),
    )


def _hide(texts, record, name):
    """Sentences about a named building without the identifiers it has in the Database."""
    identifier = str(getattr(record, "building_id", "record"))
    if name == identifier:
        return tuple(texts)
    parts = [
        str(part["component_id"])
        for part in getattr(record, "components", None) or ()
        if part.get("component_id") is not None
    ]
    hidden = []
    for text in texts:
        text = text.replace(identifier, name)
        for part in parts:
            text = text.replace(f": {part}", "")
        hidden.append(text)
    return tuple(hidden)


def _names(given, what="labels"):
    """Labels or groups by Database identifier, checked before any building is made."""
    given = {} if given is None else dict(given)  # a pandas Series works too
    names = {str(key): str(value) for key, value in given.items()}
    if any(not value.strip() for value in names.values()):
        raise ValueError(f"{what} need a name for each building identifier")
    return names


def _grouped(buildings, members):
    """Groups by the building names that results use."""
    return {
        building.identifier: members[building._source_record["building_id"]]
        for building in buildings
        if building._source_record["building_id"] in members
    }


def _check_names_used(names, seen, what="labels"):
    unknown = [key for key in names if key not in seen]
    if unknown:
        raise ValueError(
            f"{what} name buildings that are not in the stock: "
            + ", ".join(unknown[:5])
            + ". Use the Database identifiers as keys; for a column of a pandas table, "
            "set them as its index first: table.set_index('building_id')"
        )


def _sector(azimuth_deg):
    """Compass sector of a facade's outward normal, clockwise from north."""
    angle = azimuth_deg % 360
    return (
        "N"
        if angle >= 315 or angle < 45
        else "E"
        if angle < 135
        else "S"
        if angle < 225
        else "W"
    )


def _ventilation_assumption(airflow, given):
    """Where the ventilation system and its heat recovery come from, in one sentence."""
    origin = (
        "the archetype's era default, because no ventilation system is given"
        if given is None
        else "as given"
    )
    text = f"Ventilation {airflow.topology}: {origin}"
    recovery = airflow.sensible_recovery_effectiveness
    if airflow.topology == "FTX" and recovery:
        text += (
            f"; heat recovery {recovery:g} from Data's ventilation templates, sourced "
            "for the rated 0.8 of new units and the in-use 0.6 from 2022, an EPSM "
            "assumption for older units"
        )
    return text


def _delivery(heating, ventilation, year, assumptions):
    from epsm_core.specs import DeliverySpec, HeatingDeliverySpec
    from epsm_data.templates import ventilation_fan_power

    sourced = ventilation_fan_power(ventilation, year=year)
    fans = None if sourced is None else sourced.w_per_l_s
    if sourced is not None:
        assumptions.append(
            f"Fan power {fans:g} W per l/s for {ventilation} ventilation: {sourced.source}; "
            "the advised ceiling for new systems, not a measured value"
        )
    if heating == "heat_pump":
        from epsm_data.templates import heating_delivery_template

        template = heating_delivery_template("heat_pump")
        assumptions.append(
            f"Heat pump with Data's field-average seasonal COP ({template.template_id})"
        )
        values = dict(template.values["delivery"]["heating"])
        if fans is not None:
            values.setdefault("specific_fan_power_w_per_l_s", fans)
        return DeliverySpec(heating=HeatingDeliverySpec(**values))
    if heating not in {"district_heat", "electric_direct", "fuel"}:
        raise ValueError(
            "heating is 'district_heat', 'electric_direct', 'fuel' or 'heat_pump', "
            f"not {heating!r}"
        )
    efficiency = FUEL_EFFICIENCY if heating == "fuel" else 1.0
    text = (
        f"Space heating by {heating.replace('_', ' ')} at efficiency {efficiency:g}: "
        "an assumed delivery, not a calibrated one"
    )
    assumptions.append(text)
    return DeliverySpec(
        heating=HeatingDeliverySpec(
            carrier=heating,
            efficiency=efficiency,
            specific_fan_power_w_per_l_s=fans,
            source=text,
        )
    )


def building_from_archetype(
    footprint,
    *,
    category,
    construction_year,
    storeys,
    storey_height_m,
    identifier="building",
    atemp_m2=None,
    heating="district_heat",
    ventilation=None,
    climate_zone="SE.Zone3",
    calendar_year=None,
    source_crs="local_metres",
    use="normal",
):
    """Build a simulation-ready building from a footprint and a Data archetype.

    Parameters
    ----------
    footprint : shapely polygon or epsm_core.Footprint
        Outline in metres. Reproject geographic coordinates first, for example
        with ``epsm_core.gis.footprints_from_geojson``.
    category : {'single_family', 'multi_family', 'school', 'office'}
        Building type, which selects the archetype with ``construction_year``.
    construction_year : int
        Year built. The archetype's ``existing`` state is used.
    storeys : int
        Storeys above ground.
    storey_height_m : float
        Floor-to-floor height in metres.
    identifier : str, optional
        Name of the building in every result row.
    atemp_m2 : float, optional
        Heated floor area (Atemp). 0.88 times the outline floor area when omitted.
    heating : {'district_heat', 'electric_direct', 'fuel', 'heat_pump'}, optional
        Space-heating supply; district heat by default.
    ventilation : {'S', 'F', 'FT', 'FTX'}, optional
        Observed ventilation system. The archetype's era default otherwise.
    climate_zone : str, optional
        Catalogue climate classification; ``"SE.Zone3"`` by default.
    calendar_year : int, optional
        Calendar year of the operating schedules, normally the weather year.
    source_crs : str, optional
        Coordinate reference system of the footprint.
    use : {'normal', 'measured'}, optional
        ``'normal'`` is Sveby normal use at 21 °C. ``'measured'`` is Data's observed
        use of the existing stock, for comparing with measured energy. Building
        types without adopted measured values keep normal use, and say so.

    Returns
    -------
    building : epsm.Building
        The building with the archetype's constructions, operation and airflow.
    assumptions : tuple of str
        Every input that was assumed rather than given, one sentence each.

    Notes
    -----
    The window share comes from Data's facade assumptions by orientation, the
    ground model is Core's default Kiva foundation and the roof is flat. These
    are modelling choices for a quick study, not measured facts about the
    building. Use ``epsm.record_assembly`` for the full record route.
    """
    from epsm_core.specs import FacadeOverride, FacadeSpec
    from epsm_data.templates import facade_assumptions

    from .building import Building
    from .catalogue_application import resolve_building_archetype

    if category not in CATEGORIES:
        raise ValueError(
            f"category is one of {', '.join(CATEGORIES)}; got {category!r}"
        )
    _checked_use(use)
    assumptions = []
    building = Building.from_footprint(
        footprint,
        storeys=storeys,
        storey_height_m=storey_height_m,
        identifier=identifier,
        source_crs=source_crs,
    )
    building.construction_year = int(construction_year)
    geometry = building.geometry
    if atemp_m2 is None:
        atemp_m2 = ATEMP_SHARE_OF_OUTLINE * geometry.conditioned_floor_area_m2
        assumptions.append(
            f"Atemp {atemp_m2:.0f} m²: {ATEMP_SHARE_OF_OUTLINE:g} × the outline floor area, "
            "because no heated area is given"
        )
    fabric = resolve_building_archetype(
        category=category,
        construction_year=int(construction_year),
        climate_zone=climate_zone,
        ventilation=ventilation,
        tabula_reference_area_m2=atemp_m2,
        conditioned_volume_m3=geometry.conditioned_volume_m3,
        operating_standard=USES[use],
    )
    assignment = fabric["assignment"]
    assumptions.append(
        f"Constructions, operation and airflow from Data archetype "
        f"{assignment['archetype_id']} ({assignment['era']}, existing state, "
        f"{climate_zone}); renovations since construction are not inferred"
    )
    building._use, note = _use_applied(use, category, assignment["era"])
    assumptions.append(note)
    shares = facade_assumptions(category)
    by_orientation = shares["wwr_by_orientation"]
    building.facade = FacadeSpec(
        default_wwr=shares["default_wwr"],
        glazing=fabric["glazing"],
        overrides=tuple(
            FacadeOverride(
                facade_id=facade.facade_id,
                wwr=by_orientation[_sector(facade.azimuth_deg)],
            )
            for facade in geometry.facades()
            if by_orientation[_sector(facade.azimuth_deg)] != shares["default_wwr"]
        ),
    )
    assumptions.append(
        f"Window share {shares['default_wwr']:g} of the facade, N/E/S/W "
        + "/".join(f"{by_orientation[k]:g}" for k in "NESW")
        + f" (Data facade assumptions, {shares['tier']}); not measured glazing"
    )
    envelope = fabric["envelope"]
    building.foundation = envelope.foundation
    building.thermal_bridge_uplift_fraction = envelope.thermal_bridge_uplift_fraction
    assumptions.append(
        "Ground heat transfer with Core's default Kiva foundation and soil"
    )
    assumptions.append(
        "Flat roof on the extruded footprint; no neighbours or shading objects"
    )
    building.load_reference_area_m2 = atemp_m2
    report = building.apply_archetype(
        fabric["archetype"],
        calendar=None
        if calendar_year is None
        else {"calendar_year": int(calendar_year)},
    )
    assumptions.extend(item for item in report.assumptions if isinstance(item, str))
    if building.hvac is None:
        raise ValueError(
            f"{identifier}: archetype {assignment['archetype_id']} gives no ventilation "
            "system; " + "; ".join(report.requirements)
        )
    assumptions.append(_ventilation_assumption(building.hvac.airflow, ventilation))
    building.hvac = building.hvac.with_changes(
        delivery=_delivery(
            heating, building.hvac.airflow.topology, int(construction_year), assumptions
        )
    )
    building._assumptions = tuple(dict.fromkeys(assumptions))
    return building, building.assumptions


@dataclass(frozen=True)
class CheckReport:
    """Readiness of each building for one engine.

    Attributes
    ----------
    engine : str
        Engine the buildings were checked for.
    rows : tuple of dict
        One entry per building: ``building``, ``ready``, ``missing`` inputs and
        ``unsupported`` features, each a tuple of sentences.
    skipped : tuple of dict
        Records that ``Portfolio.from_stock`` could not make a building from,
        each with the ``reason``. They are not in ``rows``.
    """

    engine: str
    rows: tuple
    skipped: tuple = ()

    @property
    def ready(self):
        """True when every building can be simulated with this engine."""
        return all(row["ready"] for row in self.rows)

    def table(self):
        """Return one row per building or skipped record, with what to fix."""
        ready = sum(row["ready"] for row in self.rows)
        total = len(self.rows) + len(self.skipped)
        return Table(
            [
                dict(
                    building=row["building"],
                    ready="yes" if row["ready"] else "no",
                    to_fix=(
                        *(f"missing: {m}" for m in row["missing"]),
                        *(f"not supported: {u}" for u in row["unsupported"]),
                    ),
                )
                for row in self.rows
            ]
            + [
                dict(
                    building=item["building"],
                    ready="left out",
                    to_fix=(item["reason"],),
                )
                for item in self.skipped
            ],
            ("building", "ready", "to_fix"),
            heading=(f"{ready} of {total} buildings ready for {self.engine}",),
        )

    def __bool__(self):
        return self.ready

    def __repr__(self):
        ready = sum(row["ready"] for row in self.rows)
        if self.skipped:
            total = len(self.rows) + len(self.skipped)
            return (
                f"CheckReport({ready} of {total} buildings ready for {self.engine}, "
                f"{len(self.skipped)} left out by from_stock; "
                "see .table() for the reasons)"
            )
        if self.ready:
            return (
                f"CheckReport({ready} of {len(self.rows)} buildings ready for {self.engine}; "
                "next: portfolio.evaluate([package, ...]))"
            )
        return (
            f"CheckReport({ready} of {len(self.rows)} buildings ready for {self.engine}; "
            "see .table() for what to fix)"
        )


class Portfolio(Sequence):
    """Buildings that share one weather file and are evaluated together.

    Parameters
    ----------
    buildings : iterable of epsm.Building
        Buildings with unique identifiers. A portfolio of one is fine.
    weather : epsm_core.Weather or path
        Annual weather for every building. A path is inspected once.
    assumptions : mapping of str to sequence of str, optional
        Assumptions behind authored buildings, by identifier, so they appear in
        every result row. Buildings from ``epsm.sample()``, ``from_archetypes``
        and ``from_stock`` already carry theirs in ``building.assumptions``.

    Examples
    --------
    >>> import epsm
    >>> sample = epsm.sample()                                   # doctest: +SKIP
    >>> portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)  # doctest: +SKIP
    >>> portfolio.check(engine="rc")                             # doctest: +SKIP
    CheckReport(3 of 3 buildings ready for epsm_rc; next: portfolio.evaluate([package, ...]))
    """

    def __init__(self, buildings, *, weather=None, assumptions=None):
        from epsm_core import Weather

        from .building import Building

        if weather is None:
            raise TypeError(
                "A portfolio needs weather: pass weather='path/to/file.epw' or an "
                "epsm_core.Weather. epsm.sample().weather is a ready file, and "
                "smhi2epw.get_weather builds one for a Swedish site."
            )

        if isinstance(buildings, Building):
            buildings = [buildings]
        collected = list(buildings)
        if not collected:
            raise ValueError("A portfolio needs at least one building")
        for building in collected:
            if not isinstance(building, Building):
                raise TypeError(
                    "A portfolio holds epsm.Building objects, not "
                    f"{type(building).__name__}; see Portfolio.from_archetypes and "
                    "Portfolio.from_stock"
                )
        identifiers = [building.identifier for building in collected]
        repeated = sorted({i for i in identifiers if identifiers.count(i) > 1})
        if repeated:
            raise ValueError(
                f"Building identifiers must be unique; repeated: {', '.join(repeated)}"
            )
        self._buildings = tuple(collected)
        self.weather = (
            weather if isinstance(weather, Weather) else Weather.from_epw(weather)
        )
        for identifier, items in dict(assumptions or {}).items():
            if identifier not in identifiers:
                raise ValueError(f"assumptions name an unknown building: {identifier}")
            self[identifier]._assumptions = tuple(items)
        self.skipped = ()
        self.groups = {}

    @classmethod
    def from_archetypes(cls, buildings, *, weather, **defaults):
        """Build a portfolio from footprints and Data archetypes.

        Parameters
        ----------
        buildings : iterable of mapping
            One mapping per building with the keywords of
            ``building_from_archetype``: ``footprint``, ``category``,
            ``construction_year``, ``storeys``, ``storey_height_m`` and optionally
            ``identifier``, ``atemp_m2``, ``heating``, ``ventilation`` and
            ``use``.
        weather : epsm_core.Weather or path
            Annual weather for every building.
        **defaults
            Values used for every building that does not give its own, such as
            ``heating="district_heat"`` or ``climate_zone="SE.Zone3"``.

        Returns
        -------
        Portfolio
            With each building's assumptions recorded under its identifier.
        """
        from epsm_core import Weather

        if not isinstance(weather, Weather):
            weather = Weather.from_epw(weather)
        defaults.setdefault("calendar_year", weather.climate.calendar_year)
        built = []
        for number, item in enumerate(buildings, 1):
            options = {**defaults, **dict(item)}
            options.setdefault("identifier", f"building-{number}")
            footprint = options.pop("footprint")
            built.append(building_from_archetype(footprint, **options)[0])
        return cls(built, weather=weather)

    @classmethod
    def from_stock(
        cls,
        stock,
        *,
        weather,
        detail="simple",
        use="normal",
        labels=None,
        groups=None,
        **defaults,
    ):
        """Build a portfolio from a Database selection or its records.

        Parameters
        ----------
        stock : epsm_db.Stock or iterable of epsm_db.BuildingRecord
            A selection such as ``Database.stock(municipality=...)``, or records
            from ``stock.records()``.
        weather : epsm_core.Weather or path
            Annual weather for every building.
        detail : {'simple', 'record'}, optional
            ``'simple'`` extrudes each footprint by its storey count and applies
            the Data archetype. ``'record'`` builds the detailed record model
            of ``epsm.record_assembly``: measured roofs, basements and attics,
            EPC Atemp, ventilation, heating carrier and programme shares.
        use : {'normal', 'measured'}, optional
            ``'normal'`` is Sveby normal use at 21 °C. Use ``'measured'``, Data's
            observed use of the existing stock, to compare with energy
            declarations: ``results.table("epc")``. Building types without
            adopted measured values keep normal use, and say so.
        labels : mapping of str to str or pandas.Series, optional
            Names, by Database identifier, to show instead of the Database identifiers in tables, plots
            and exports. Buildings that are not named keep their identifier. The
            run files in ``results.directory`` are not for sharing: they hold
            the full building models.
        groups : mapping of str to str or pandas.Series, optional
            Group of each building, by Database identifier, such as a street or a
            building period. ``results.table(groups=True)``,
            ``results.savings(groups=True)`` and ``results.compare(...)`` use them.
        **defaults
            Choices for inputs a record does not hold. For ``'simple'``, as for
            ``from_archetypes``: ``heating``, ``climate_zone`` and
            ``storey_height_m`` (3.0 m when the record has none). For
            ``'record'``, the overrides of ``EPSMBuilding.from_record``, such
            as ``heating`` and ``ventilation``.

        Returns
        -------
        Portfolio
            One building per usable record. ``portfolio.skipped`` lists the
            records that could not become a building, each with the reason.

        Raises
        ------
        ValueError
            No record could become a building, or an option has an unknown value.
        TypeError
            An option does not exist for this ``detail``. Both errors list the
            choices, and are raised before any record is read.

        Notes
        -----
        A record model without a heating carrier, from its EPC or from
        ``heating=``, reports heat demand only, so its delivered energy, energy
        carbon and energy cost stay incomplete. The assumptions of a record
        model are its receipt's; ``building.assumptions`` lists them.
        """
        if detail not in ("simple", "record"):
            raise ValueError(f"detail is 'simple' or 'record', not {detail!r}")
        _checked_use(use)
        _check_options(defaults, detail)
        names, members = _names(labels), _names(groups, "groups")
        if detail == "record":
            return cls._from_record_models(
                stock, weather, defaults, use, names, members
            )
        from epsm_core import Weather

        if not isinstance(weather, Weather):
            weather = Weather.from_epw(weather)
        defaults.setdefault("calendar_year", weather.climate.calendar_year)
        height = defaults.pop("storey_height_m", None)
        records = stock.iter_records() if hasattr(stock, "iter_records") else stock
        built, skipped, seen = [], [], set()
        for record in records:
            identifier = str(getattr(record, "building_id", "record"))
            seen.add(identifier)
            name = names.get(identifier, identifier)
            try:
                category = getattr(record.type, "value", record.type)
                facts = record.facts or {}
                year = facts.get("construction_year")
                storeys = record.storeys or facts.get("storeys")
                if category not in CATEGORIES:
                    raise ValueError(f"no archetype for building type {category}")
                if record.geometry is None:
                    raise ValueError("the record has no footprint")
                notes = []
                if not year and getattr(record, "single_building_epc", False):
                    year = record.observation("EgenNybyggAr", integer=True)[0]
                    if year:
                        notes.append(
                            f"Construction year {year} from the energy declaration; "
                            "the register has none"
                        )
                if not year:
                    raise ValueError("the record has no construction year")
                if not storeys:
                    raise ValueError("the record has no storey count")
                storey_height = facts.get("storey_height_m") or height
                if storey_height is None:
                    storey_height = TYPICAL_STOREY_HEIGHT_M
                    notes.append(
                        f"Storey height {storey_height:g} m assumed; the record has none"
                    )
                building, more = building_from_archetype(
                    record.geometry,
                    category=category,
                    construction_year=int(year),
                    storeys=int(storeys),
                    storey_height_m=float(storey_height),
                    identifier=name,
                    atemp_m2=record.atemp_m2 or None,
                    source_crs=getattr(record, "crs", "EPSG:3006"),
                    use=use,
                    **defaults,
                )
            except (ValueError, TypeError, KeyError) as error:
                (reason,) = _hide([str(error)], record, name)
                skipped.append({"building": name, "reason": reason})
                continue
            building._source_record = _source_summary(record, identifier)
            building._assumptions = _hide(
                (
                    f"Geometry: footprint of record {identifier} extruded by "
                    f"{storeys} storeys",
                    *notes,
                    *more,
                ),
                record,
                name,
            )
            built.append(building)
        _check_names_used(names, seen)
        _check_names_used(members, seen, "groups")
        if not built:
            reasons = "; ".join(f"{s['building']}: {s['reason']}" for s in skipped[:5])
            raise ValueError(f"No record could become a building ({reasons})")
        portfolio = cls(built, weather=weather)
        portfolio.groups = _grouped(built, members)
        portfolio.skipped = tuple(
            {**item, "reason": item["reason"] + SIMPLE_HINT} for item in skipped
        )
        return portfolio

    @classmethod
    def _from_record_models(cls, stock, weather, overrides, use, names, members):
        """Detailed record models as authoring buildings, one per usable record."""
        from epsm_core import Weather

        from .record_assembly import EPSMBuilding, ModelAssemblyError, ModelPolicy

        if not isinstance(weather, Weather):
            weather = Weather.from_epw(weather)
        records = stock.iter_records() if hasattr(stock, "iter_records") else stock
        policy = ModelPolicy(operating_standard=USES[use])
        built, skipped, seen = [], [], set()
        for record in records:
            identifier = str(getattr(record, "building_id", "record"))
            seen.add(identifier)
            name = names.get(identifier, identifier)
            if getattr(record, "geometry", None) is None:
                skipped.append(
                    {"building": name, "reason": "the record has no footprint"}
                )
                continue
            try:
                model, receipt = EPSMBuilding.from_record(
                    record,
                    weather=weather,
                    policy=policy,
                    overrides=dict(overrides) or None,
                    preflight=False,
                )
                building = model.to_building()
            except ModelAssemblyError as error:
                reasons = _hide(error.receipt.errors or [str(error)], record, name)
                skipped.append({"building": name, "reason": "; ".join(reasons)})
                continue
            except ValueError as error:
                (reason,) = _hide([str(error)], record, name)
                skipped.append({"building": name, "reason": reason})
                continue
            building.identifier = name
            building.construction_year = receipt.fields["construction_year"][
                "model_value"
            ]
            building._source_record = _source_summary(record, identifier)
            building._use, note = _use_applied(
                use,
                record.type.value,
                receipt.identities["archetype_assignment"]["era"],
            )
            building._assumptions = _hide(
                (
                    f"Geometry and systems: record model of {identifier} "
                    "(epsm.record_assembly, policy ubem_v1)",
                    note,
                    *receipt.assumptions,
                    *receipt.quality,
                ),
                record,
                name,
            )
            built.append(building)
        _check_names_used(names, seen)
        _check_names_used(members, seen, "groups")
        if not built:
            reasons = "; ".join(f"{s['building']}: {s['reason']}" for s in skipped[:5])
            raise ValueError(f"No record could become a building ({reasons})")
        portfolio = cls(built, weather=weather)
        portfolio.groups = _grouped(built, members)
        portfolio.skipped = tuple(skipped)
        return portfolio

    def __len__(self):
        return len(self._buildings)

    def __getitem__(self, index):
        if isinstance(index, str):
            for building in self._buildings:
                if building.identifier == index:
                    return building
            raise KeyError(index)
        return self._buildings[index]

    @property
    def buildings(self):
        """The buildings, in order."""
        return self._buildings

    @property
    def assumptions(self):
        """Assumptions behind each building, by identifier."""
        return {
            building.identifier: building.assumptions for building in self._buildings
        }

    def check(self, engine="rc"):
        """Say whether each building is ready to simulate, and what to fix.

        Parameters
        ----------
        engine : {'rc', 'energyplus'}, optional
            Engine to check for. ``'rc'`` (the default) is the reduced-order
            model and needs no EnergyPlus install.

        Returns
        -------
        CheckReport
            One row per building. It is true when all of them are ready. No
            simulation runs and nothing is written.
        """
        from .evaluate import engine_name, readiness_with_weather

        key = engine_name(engine)
        rows = []
        for building in self._buildings:
            readiness = readiness_with_weather(building, key, self.weather)
            rows.append(
                dict(
                    building=building.identifier,
                    ready=readiness.ready,
                    missing=tuple(readiness.missing),
                    unsupported=tuple(readiness.unsupported),
                )
            )
        return CheckReport(key, tuple(rows), self.skipped)

    def evaluate(
        self,
        packages,
        *,
        engine="rc",
        period=DEFAULT_PERIOD,
        prices=None,
        factors=None,
        discount_rate=0.03,
        price_year=None,
        workers=1,
        replacements=True,
        design_outdoor_temperature_c=None,
        directory=None,
        engine_options=None,
        renovations=None,
        assessment=None,
    ):
        """Run energy, climate impact and cost for every building and package.

        The baseline of each building is always included. Each package is
        applied through Core's ``Building.renovate``, every reached state is
        simulated once, and LCA assesses climate impact and cost from that
        energy.

        Parameters
        ----------
        packages : sequence of str, RenovationPackage or StagedPackage
            Packages to compare. A ready-made package can be given by its
            catalogue name alone: ``["envelope", "deep"]``. Names must be unique.
        engine : {'rc', 'energyplus'}, optional
            ``'rc'`` (default) needs no further install. ``'energyplus'`` needs
            EnergyPlus on this machine.
        period : (int, int) or int, optional
            First and last calendar year of the assessment, both included;
            ``(2027, 2076)`` is 50 years. A plain number of years starts in
            2027, so ``30`` is ``(2027, 2056)``.
        prices : mapping or str, optional
            Energy price per carrier in SEK/kWh, such as
            ``{"district_heat": 1.1, "electricity": 1.8}``, or the name of a Data
            price scenario. Data's ``constant`` scenario by default.
        factors : mapping or str, optional
            Climate factor per carrier in kg CO2e/kWh, or the name of a Data
            scenario. Data's ``constant`` scenario by default.
        discount_rate : float, optional
            Real annual rate for present values. 0.03 by default, the rate of the
            EU cost-optimal method's macroeconomic calculation (Delegated
            Regulation (EU) No 244/2012). Pass 0 for undiscounted costs.
        price_year : int, optional
            Price level for the catalogue's cost estimates, which come from
            different years. Each is moved with Data's construction cost
            indices. The latest index year by default.
        workers : int, optional
            Buildings evaluated in parallel processes on this machine. Large
            campaigns belong in Workflows.
        replacements : bool, optional
            Count replacement of the renovation work whose service life ends
            within the period (B4, and its cost). True by default.
        design_outdoor_temperature_c : float, optional
            The site's design outdoor temperature (DVUT). It sizes heat pumps
            and the heat generator each building already has, so that a
            heat-pump stage counts the generator it takes out. The lowest
            daily mean of the weather file when omitted, listed as an
            assumption.
        directory : str or pathlib.Path, optional
            Folder for the saved evaluations. A new temporary folder by default,
            which the system may clear; ``results.directory`` names it. Each
            simulation gets its own subfolder.
        engine_options : mapping, optional
            Keywords passed to the engine, such as ``{"settings": RCSettings(...)}``
            or ``{"timeout_seconds": 3600}``.
        renovations : epsm_data.RenovationCatalogue, optional
            Your own loaded renovation catalogue, for example with a private
            cost overlay (``RenovationCatalogue.load(library, costs=path)``) or
            your own packages. Data's bundled catalogue otherwise.
        assessment : mapping, optional
            Further ``epsm_lca.AssessmentSettings`` choices for advanced use,
            such as ``{"material_modules": ("A1A3", "A4", "A5.1")}`` or extra
            ``material_factors``. They override the defaults set here.

        Returns
        -------
        PortfolioResults
            One row per building, package and stage, each with coverage,
            assumptions and a provenance identity. Try ``.table()``,
            ``.plot("carbon")`` and ``.export("results.xlsx")``.

        Raises
        ------
        ValueError
            A package names an unknown measure, a stage year is outside the
            period, or two packages share a name. Raised before any simulation.

        Notes
        -----
        A measure that does not fit a building is listed in that row's
        ``not_applicable`` and the rest of the package applies. A building that
        is not ready, or whose simulation fails, gives rows with that status
        and does not stop the others. A missing price, factor or cost shows as
        missing with its reason; it is never counted as zero.
        """
        from .evaluate import evaluate

        return evaluate(
            self._buildings,
            packages,
            weather=self.weather,
            engine=engine,
            period=period,
            prices=prices,
            factors=factors,
            discount_rate=discount_rate,
            price_year=price_year,
            workers=workers,
            replacements=replacements,
            design_outdoor_temperature_c=design_outdoor_temperature_c,
            directory=directory,
            engine_options=engine_options,
            renovations=renovations,
            assessment=assessment,
            assumptions=self.assumptions,
            skipped=self.skipped,
            groups=self.groups,
        )

    def __repr__(self):
        skipped = f", {len(self.skipped)} records skipped" if self.skipped else ""
        return (
            f"Portfolio({len(self)} building{'s' if len(self) != 1 else ''}{skipped}; "
            "try .check(), then .evaluate([package, ...]))"
        )
