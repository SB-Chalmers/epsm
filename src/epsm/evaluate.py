"""Energy, climate impact and cost for buildings and renovation packages in one call.

``evaluate`` connects steps the packages already own: Core applies each package
through ``Building.renovate``, an engine calculates annual energy for every reached
state, and LCA assesses climate impact and cost from that energy. This module adds
no physics. It orders the calls, keeps what each row covers and assumes, and never
shows a missing value as zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from tempfile import mkdtemp

from ._declared_energy import compare_with_declaration, heating_to_compare
from ._defaults import DEFAULT_PERIOD
from ._engines import (
    ENGINES,
    engine_name,
    fallback_settings,
    ground_settings,
    resolve_engine_options,
)
from ._logging import context_logger
from .packages import RenovationPackage, StagedPackage
from .provenance import implementation_identity
from .results import identity

logger = context_logger(__name__)

__all__ = ["ENGINES", "evaluate", "design_temperature_from_weather"]

#: Engine names accepted by ``check`` and ``evaluate``, with the name saved in results.
#: Data's carrier names for the scenario files, by the carrier name used in results.
_SCENARIO_CARRIERS = {
    "district_heat": "district_heating",
    "electricity": "electricity",
    "fuel": "fuel",
}
BASELINE = "Baseline"
#: Energy carriers with their own column, by the name the energy result uses.
CARRIER_COLUMNS = {
    "district_heat": "district_heat_kwh",
    "electricity": "electricity_kwh",
    "fuel": "fuel_kwh",
}


def _schedule_years(value):
    """Calendar years named by the schedules inside one Core input."""
    from epsm_core.specs import ScheduleSpec
    from pydantic import BaseModel

    if isinstance(value, ScheduleSpec):
        return set(value.declared_years)
    if isinstance(value, BaseModel):
        items = (getattr(value, name) for name in type(value).model_fields)
    elif isinstance(value, dict):
        items = value.values()
    elif isinstance(value, (list, tuple)):
        items = value
    else:
        return set()
    return set().union(*map(_schedule_years, items))


def readiness_with_weather(building, engine, weather):
    """Core's readiness, plus whether the schedules belong to the weather year.

    Schedules with a value per hour or dated periods hold for one calendar year,
    and an engine refuses to run them with weather for another.
    """
    readiness = building.readiness(engine=engine)
    years = _schedule_years(
        (
            building.operation,
            building.hvac,
            building.zone_uses,
            building.unconditioned_exchange,
        )
    ) - {weather.calendar_year}
    if not years:
        return readiness
    written = ", ".join(map(str, sorted(years)))
    return replace(
        readiness,
        unsupported=(
            *readiness.unsupported,
            f"operating schedules for {written} with weather for "
            f"{weather.calendar_year}: build the building again with this weather "
            "(calendar_year= in building_from_archetype), or use weather for "
            f"{written}",
        ),
    )


def design_temperature_from_weather(weather):
    """Lowest daily mean outdoor temperature in a weather file, in degrees Celsius.

    Heat-pump measures size the unit from the design heat load. Without a site
    value, ``evaluate`` uses this one and lists it as an assumption. It comes
    from one weather year, so it is not the 30-year design value (DVUT) a
    designer would use; pass ``design_outdoor_temperature_c`` for that.

    Parameters
    ----------
    weather : epsm_core.Weather
        Inspected annual weather. Its EPW file is read; nothing is written.
    """
    temperatures = []
    with open(weather.path, encoding="utf-8", errors="replace") as handle:
        for index, line in enumerate(handle):
            fields = line.split(",")
            if index >= 8 and len(fields) > 6:
                temperatures.append(float(fields[6]))
    days = [temperatures[i : i + 24] for i in range(0, len(temperatures) - 23, 24)]
    if not days:
        raise ValueError(
            f"{weather.path}: no hourly rows to take a design temperature from"
        )
    return round(min(sum(day) / 24 for day in days), 1)


@lru_cache(maxsize=1)
def _catalogues():
    from epsm_data import Catalogue, RenovationCatalogue

    catalogue = Catalogue.load()
    return catalogue, RenovationCatalogue.load(catalogue)


@lru_cache(maxsize=1)
def _rc_preparation_cache():
    """One RC preparation cache per process, so worker processes each get their own.

    RC keys its entries by weather checksum, settings and installed code, and
    bounds the cache, so sharing it across buildings and evaluate() calls is safe.
    """
    from epsm_rc import PreparationCache

    return PreparationCache()


def _scenarios():
    try:
        from epsm_data.lifecycle import load_carrier_scenarios
    except ImportError:
        return None
    return load_carrier_scenarios()


def _from_scenario(quantity, scenario, start_year, years, wrap):
    """Carrier values of one Data scenario, and why any of them is missing."""
    scenarios = _scenarios()
    if scenarios is None:
        return {}, (
            f"Carrier {quantity.replace('_', ' ')}s: the installed epsm_data has no "
            f"scenario files; pass {'factors' if quantity == 'climate_factor' else 'prices'}"
            "={carrier: value}",
        )
    values, missing = {}, []
    for carrier, data_name in _SCENARIO_CARRIERS.items():
        try:
            trajectory = scenarios.get(data_name, quantity, scenario)
            series = trajectory.values_for(start_year, years)
        except (LookupError, ValueError) as error:
            missing.append(
                f"{carrier} {quantity.replace('_', ' ')} ({scenario}): {error}"
            )
            continue
        values[carrier] = wrap(
            tuple(series), f"epsm_data {scenario} scenario: {trajectory.describe()}"
        )
    return values, tuple(missing)


def _carrier_factors(factors, start_year, years):
    """B6 climate factors by carrier from a mapping, a scenario name or Data's default."""
    from epsm_data import EnvironmentalFactor
    from epsm_lca.profiles import FactorTrajectory

    def wrap(series, source):
        if len(set(series)) == 1:
            return EnvironmentalFactor(series[0], "kWh", "B6", source)
        return FactorTrajectory.from_values(series, "kgCO2e/kWh", source)

    if factors is None or isinstance(factors, str):
        return _from_scenario(
            "climate_factor", factors or "constant", start_year, years, wrap
        )
    return {
        carrier: EnvironmentalFactor(
            value, "kWh", "B6", "Constant kg CO2e/kWh passed to evaluate(factors=...)"
        )
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else value
        for carrier, value in dict(factors).items()
    }, ()


def _carrier_prices(prices, currency, start_year, years):
    """Energy prices by carrier from a mapping, a scenario name or Data's default."""
    from epsm_lca.profiles import FactorProfile, FactorTrajectory

    unit = f"{currency}/kWh"

    def wrap(series, source):
        if len(set(series)) == 1:
            return FactorProfile.constant(series[0], unit, source)
        return FactorTrajectory.from_values(series, unit, source)

    if prices is None or isinstance(prices, str):
        return _from_scenario("price", prices or "constant", start_year, years, wrap)
    return {
        carrier: FactorProfile.constant(
            value, unit, f"Constant {unit} passed to evaluate(prices=...)"
        )
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else value
        for carrier, value in dict(prices).items()
    }, ()


def _period(period):
    """Return (start_year, years) from ``(first_year, last_year)`` or a year count.

    A year count starts in ``DEFAULT_PERIOD``'s first year, so ``50`` and the default
    ``(2027, 2076)`` are the same period.
    """
    if isinstance(period, (tuple, list)) and len(period) == 2:
        first, last = period
        if any(isinstance(y, bool) or not isinstance(y, int) for y in (first, last)):
            raise ValueError(
                "period years are whole calendar years, such as (2027, 2076)"
            )
        if last < first:
            raise ValueError(f"period ends ({last}) before it starts ({first})")
        return first, last - first + 1
    if isinstance(period, int) and not isinstance(period, bool) and period > 0:
        return DEFAULT_PERIOD[0], period
    raise ValueError(
        "period is (first_year, last_year), such as (2027, 2076), or a number of years"
    )


@dataclass(frozen=True)
class Plan:
    """Everything one evaluation run shares between buildings; values only."""

    packages: tuple
    engine: str
    engine_options: dict
    ground_fallback: object
    weather_path: str
    weather_year: int | None
    start_year: int
    years: int
    factors: object = None
    prices: object = None
    currency: str = "SEK"
    discount_rate: float = 0.03
    price_year: int | None = None
    replacements: bool = True
    design_outdoor_temperature_c: float | None = None
    directory: str | None = None
    renovations: object = None
    assessment: dict = field(default_factory=dict)
    assumptions: tuple = ()
    building_assumptions: dict = field(default_factory=dict)


def _weather(plan):
    from epsm_core import Weather

    return Weather.from_epw(plan.weather_path, calendar_year=plan.weather_year)


def _mean_setpoint(building, year):
    """Heating setpoint of the building's main use, averaged over the year's hours."""
    schedule = getattr(building.operation, "heating_setpoint", None)
    if schedule is None:
        return None
    try:
        hours = schedule.hourly(year)
    except ValueError:  # schedules of another year; readiness reports it
        return None
    return round(sum(hours) / len(hours), 2)


def _empty_row(building, package, stage, stage_name, year, plan, **values):
    row = dict(
        building=building.identifier,
        package=package,
        package_id=None,
        stage=stage,
        stage_name=stage_name,
        year=year,
        measures=(),
        status="incomplete",
        engine=plan.engine,
        use=building._use,
        heating_setpoint_c=_mean_setpoint(building, plan.weather_year),
        energy_boundary=None,
        reference_area_m2=building.effective_load_reference_area_m2,
        delivered_kwh=None,
        delivered_kwh_m2=None,
        delivered_by_carrier=None,
        **dict.fromkeys(CARRIER_COLUMNS.values()),
        space_heating_kwh=None,
        heating_kwh_m2=None,
        heating_added_kwh_m2=None,
        energy_saving_kwh=None,
        carbon_a1_a5_kgco2e=None,
        carbon_b4_kgco2e=None,
        carbon_b6_kgco2e=None,
        carbon_c_kgco2e=None,
        carbon_total_kgco2e=None,
        carbon_saving_kgco2e=None,
        carbon_payback_years=None,
        investment=None,
        energy_cost_per_year=None,
        investment_present_value=None,
        energy_present_value=None,
        replacement_present_value=None,
        residual_value=None,
        global_cost=None,
        cost_payback_years=None,
        currency=plan.currency,
        coverage={},
        limits=(),
        missing=(),
        not_applicable=(),
        assumptions=(),
        provenance_id=None,
        evaluation_id=None,
    )
    row.update(values)
    return row


def _authored_lives(package):
    """Service lives stated on a package's own ``RenovationMeasure`` records.

    LCA reads the lives of catalogue measures from the catalogue. An authored
    measure is not in it, and Core keeps only its operations, so its life is
    passed by measure ID. A measure without one stays reported as missing.
    """
    from epsm_lca.replacement import ServiceLife

    return {
        step.measure_id: ServiceLife(
            step.service_life_years,
            "; ".join(("authored measure service_life_years", *step.source_references)),
        )
        for _, part in package.stages
        for step in part.measures
        if getattr(step, "service_life_years", None) is not None
    }


def _assess(final, evaluations, plan, stage_years, found=None, lives=None):
    """LCA and LCC rows for the baseline and each Core step of one pathway.

    Returns one partial row per Core step (0 is the baseline), each with carbon
    by module group, cost, coverage and the reasons anything is missing.
    ``found`` is the building before any step; its windows and equipment are
    replaced when their service lives end, until a step takes them out.
    ``lives`` are the service lives of authored measures, by measure ID; lives
    given in ``assessment`` replace them.
    """
    from epsm_lca import AssessmentSettings, CostSettings, assess_pathway

    catalogue, renovations = _catalogues()
    renovations = plan.renovations or renovations
    span_start = plan.start_year
    factors, factor_gaps = _carrier_factors(plan.factors, span_start, plan.years)
    prices, price_gaps = _carrier_prices(
        plan.prices, plan.currency, span_start, plan.years
    )
    choices = dict(
        carrier_factors=factors,
        include_replacements=plan.replacements,
        flat_profile_for_annual_energy=True,
    )
    area = final.effective_load_reference_area_m2
    if area:
        choices.update(
            reference_area_m2=area, reference_area_basis="load reference area (Atemp)"
        )
    choices["start_year"] = plan.start_year
    if stage_years:
        choices["stage_years"] = tuple(stage_years)
    found = final if found is None else found
    existing, notes = _existing_components(found, plan)
    if existing is not None:
        choices["existing"] = existing
    choices.update(plan.assessment)
    choices["service_lives"] = {**(lives or {}), **choices.get("service_lives", {})}
    settings = AssessmentSettings.from_building(
        final,
        period_years=plan.years,
        catalogue=catalogue,
        renovations=renovations,
        **choices,
    )
    energy, energy_gaps = {}, {}
    for step, evaluation in enumerate(evaluations):
        try:
            energy[step] = evaluation.annual_energy()
        except ValueError as error:
            energy_gaps[step] = f"Energy: {error}"
    model_prices = _ModelPrices.load()
    cost_settings = CostSettings.from_catalogue(
        renovations,
        currency=plan.currency,
        price_year=plan.price_year,
        cost_model=model_prices,
        carrier_prices=prices,
        discount_rate=plan.discount_rate,
        flat_profile_for_annual_energy=True,
        **settings.cost_basis(),
    )
    cost_settings, more = _equipment_prices(
        found, renovations, cost_settings, plan, priced=settings.existing is not None
    )
    notes += more
    pathway = assess_pathway(final, settings, cost_settings, energy=energy)
    proxies = _proxy_steps(pathway.carbon)
    fallbacks = _fallback_steps(pathway.carbon, catalogue, renovations)
    unfitted = _cost_model_is_uncalibrated()
    running = {o.step: o for o in pathway.cost.operating}
    settings_id = identity(
        dict(
            lca=settings.to_dict(),
            cost=pathway.cost.to_dict()["producer"],
            prices={k: v.to_dict() for k, v in prices.items()},
            discount_rate=plan.discount_rate,
        )
    )
    counts_removal = any(m.startswith("C") for m in settings.material_modules)
    labels = {
        "materials": "",
        "replacements": "",
        "existing_components": "",
        "energy": "",
        "investment": "Cost: ",
        "operating_cost": "Energy cost: ",
        "replacement_cost": "Replacement cost: ",
    }
    rows, applied = [], set()
    for row in pathway.rows:
        step, marks = row.step, row.coverage
        applied.update(row.measure_ids)
        modelled = model_prices.notes(applied) if model_prices else ()
        state = {part: mark["status"] for part, mark in marks.items()}
        b4_parts = {state["replacements"], state["existing_components"]}
        missing = [gap for s, gap in energy_gaps.items() if s in (0, step)]
        for part, label in labels.items():
            if state[part] == "incomplete":
                missing += [f"{label}{reason}" for reason in marks[part]["reasons"]]
        if state["energy"] == "incomplete":
            missing += factor_gaps
        if state["operating_cost"] == "incomplete":
            missing += price_gaps
        covered = {
            "energy": "covered" if step in energy else "incomplete",
            "carbon_a1_a5": state["materials"],
            "carbon_b4": "incomplete"
            if "incomplete" in b4_parts
            else "covered"
            if "covered" in b4_parts
            else "excluded",
            "carbon_b6": state["energy"],
            "carbon_c": state["materials"] if counts_removal else "excluded",
            "investment": state["investment"],
            "energy_cost": state["operating_cost"],
            "replacement_cost": state["replacement_cost"],
        }
        operating = running.get(step)
        rows.append(
            dict(
                measures=tuple(row.measure_ids),
                carbon_a1_a5_kgco2e=row.carbon["A1-A5"],
                carbon_b4_kgco2e=row.carbon["B4"] if plan.replacements else None,
                carbon_b6_kgco2e=row.carbon["B6"],
                carbon_c_kgco2e=row.carbon["C"] if counts_removal else None,
                carbon_total_kgco2e=row.carbon["total"],
                carbon_saving_kgco2e=row.carbon["savings"] if step else None,
                carbon_payback_years=row.carbon["payback_years"] if step else None,
                investment=row.cost["investment"],
                energy_cost_per_year=None if operating is None else operating.annual,
                investment_present_value=row.cost["investment_present_value"],
                energy_present_value=row.cost["operating_present_value"],
                replacement_present_value=row.cost["replacement_present_value"]
                if plan.replacements
                else None,
                residual_value=row.cost["residual_value"]
                if plan.replacements
                else None,
                global_cost=row.cost["global_cost"],
                cost_payback_years=row.cost["discounted_payback_years"],
                coverage=covered,
                limits=tuple(
                    name
                    for name, applies in (
                        (
                            "uncalibrated costs",
                            unfitted
                            and (
                                row.cost["investment"]
                                or row.cost["replacement_present_value"]
                            ),
                        ),
                        ("proxy climate factors", any(s <= step for s in proxies)),
                        (
                            "fallback climate factors",
                            any(s <= step for s in fallbacks),
                        ),
                    )
                    if applies
                ),
                missing=tuple(dict.fromkeys(missing)),
                assumptions=(*notes, *modelled),
                settings_id=settings_id,
            )
        )
    return rows


#: Data's service-life kind of each existing-equipment product.
EQUIPMENT_KINDS = {
    "heat_generator.district_heating_substation": "district_heating_substation",
    "heat_generator.electric_boiler": "boiler",
    "heat_generator.boiler_oil": "boiler",
    "heat_generator.boiler_gas": "boiler",
    "heat_generator.boiler_biomass": "boiler",
    "heat_pump.air_water_unit": "heat_pump",
    "fan.exhaust_300": "ventilation_unit",
    "ahu.ftx_300": "ventilation_unit",
}
#: Catalogue measure whose price stands for replacing an existing window like for like.
WINDOW_REPLACEMENT = "replace_window.u_1_22"


def _proxy_steps(carbon):
    """Steps whose material or replacement impact uses a proxy climate factor."""
    steps = set()
    for record in carbon.coverage():
        for part in ("material", "replacement"):
            kinds = record.get("sources", {}).get(part, {}).get("by_source_kind", {})
            if kinds.get("proxy"):
                steps.add(record["step"])
    return steps


def _fallback_sources(catalogue, renovations):
    """Factor sources of the references that stand on a public fallback value.

    Data fills an EPD-based reference with a public value until the EPD is
    fetched on this machine, and says "fallback" in the reference's name while
    it does. LCA writes a factor's source as ``identifier | method | url``.
    """
    references = list(getattr(catalogue, "carbon_references", {}).values())
    for candidate in renovations:
        references += [p.carbon_reference for p in candidate.products]
    return {
        f"{r.identifier} | {r.method} | "
        for r in references
        if r is not None and "fallback" in (r.name or "").lower()
    }


def _fallback_steps(carbon, catalogue, renovations):
    """Steps with a material or replacement impact from a public fallback factor."""
    sources = tuple(_fallback_sources(catalogue, renovations))
    if not sources:
        return set()
    data = carbon.to_dict()
    return {
        step["step"]
        for step in (data["baseline"], *data["stages"])
        for record in step["contributions"]
        if str(record.get("source", "")).startswith(sources)
    }


class _ModelPrices:
    """Data's cost model, for measures that have no example price of their own.

    A measure is priced here only when the catalogue gives it no estimate at all
    and its kind of work has a fitted calibration factor. Catalogue estimates,
    also partial ones, are kept as they are.
    """

    def __init__(self, model):
        self.model = model
        self.price_year = model.price_year
        self.used = {}

    @classmethod
    def load(cls):
        try:
            from epsm_data.renovation import load_cost_model
        except ImportError:
            return None
        model = load_cost_model()
        if not getattr(model, "fitted_to", None):
            return None
        return cls(model)

    def estimate(self, candidate):
        if candidate.cost is not None:
            raise KeyError(candidate.candidate_id)
        work = self.model.measures[candidate.candidate_id]["work_type"]
        fitted = self.model.fitted_work_types
        if fitted is not None and work not in fitted:
            raise KeyError(candidate.candidate_id)
        estimate = self.model.estimate(candidate)
        self.used[candidate.candidate_id] = tuple(
            note for note in estimate.notes if "not included" in note
        )
        return estimate

    def notes(self, measure_ids):
        """One sentence per measure of a row that the model priced."""
        return tuple(
            f"{measure} is priced from Data's cost model, which has no example "
            "price for it"
            + "".join(f"; {note.rstrip('.')}" for note in self.used[measure])
            for measure in sorted(set(measure_ids) & set(self.used))
        )


@lru_cache(maxsize=1)
def _cost_model_is_uncalibrated():
    """Whether Data's cost model still has its unfitted calibration factors."""
    try:
        from epsm_data.renovation import load_cost_model
    except ImportError:
        return False
    return load_cost_model().fitted_to is None


def _existing_components(found, plan):
    """Service lives and ages of what the building already has, and the notes on them.

    Windows and recorded equipment are replaced like for like each time their
    life ends, counted from the construction year. Without a construction year,
    or when replacements are not counted, nothing is passed and the note says so.
    """
    if not plan.replacements or "existing" in plan.assessment:
        return None, []
    try:
        from epsm_data.lifecycle import load_service_lives
        from epsm_lca import ExistingComponents
    except ImportError:
        return None, []
    year = getattr(found, "construction_year", None)
    if year is None:
        return None, [
            "Replacement of the existing windows and equipment is not counted: the "
            "building has no construction year"
        ]
    existing = ExistingComponents.from_data(
        load_service_lives(), construction_year=year, components=EQUIPMENT_KINDS
    )
    return existing, [
        "Existing windows, heat generator and ventilation unit are replaced like for "
        f"like when their service lives end, counted from {year} and assumed "
        "replaced on schedule since then (Data service lives)"
    ]


def _equipment_prices(found, renovations, cost_settings, plan, *, priced):
    """Add replacement and removal prices of existing parts to the cost settings.

    Prices come from Data's cost model, moved to the plan's price year. A heat
    generator's price has a part per unit and a part per kW, so its rate is
    worked out for the size recorded on this building.
    """
    try:
        from epsm_data.renovation import load_cost_model
        from epsm_lca.cost import ComponentPrice
    except ImportError:
        return cost_settings, []
    model = load_cost_model()
    table = getattr(model, "existing_equipment", {})
    if "removal_prices" not in getattr(cost_settings, "__dataclass_fields__", {}):
        return cost_settings, []
    move = {"labour": 1.0, "total": 1.0}
    if plan.price_year is not None and plan.price_year != model.price_year:
        from epsm_data.lifecycle import load_cost_indices

        indices = load_cost_indices()
        for centre in move:
            move[centre] = indices.get(centre, "multi_family").factor(
                model.price_year, plan.price_year
            )
    source = "epsm_data cost model, existing equipment"
    existing_prices, removal_prices, notes = {}, {}, []
    for item in found.installations:
        product, size = item.product_id, item.quantity
        if product not in table or product not in EQUIPMENT_KINDS or not size:
            continue
        unit = table[product].unit
        removal_prices[product] = ComponentPrice(
            model.removal_cost(product, size) / size * move["labour"], unit, source
        )
        existing_prices[EQUIPMENT_KINDS[product]] = ComponentPrice(
            model.replacement_cost(product, size) / size * move["total"], unit, source
        )
    if removal_prices:
        notes.append(
            "Taking out a replaced heat generator or ventilation unit is priced as "
            "labour from Data's cost model (assumed hours)"
        )
    if not priced:
        return replace(cost_settings, removal_prices=removal_prices), notes
    window = cost_settings.estimates.get(WINDOW_REPLACEMENT)
    if window is not None and window.coverage == "complete":
        rate = sum(i.rate for i in window.items if i.driver == "window_area_m2")
        if rate and all(i.driver == "window_area_m2" for i in window.items):
            existing_prices["window"] = ComponentPrice(
                rate, "m2", f"catalogue price of {WINDOW_REPLACEMENT}"
            )
    notes.append(
        "Existing parts are bought again at Data's cost-model prices for equipment "
        "(Danish Energy Agency figures for heat generators) and at the catalogue "
        f"price of {WINDOW_REPLACEMENT} for windows"
    )
    prices = {**existing_prices, **cost_settings.existing_prices}
    return replace(
        cost_settings, existing_prices=prices, removal_prices=removal_prices
    ), notes


def _heating_values(building, evaluation):
    """Heating per m² on the basis of an energy declaration, the same for every state."""
    declared = (building._source_record or {}).get("declared_energy") or {}
    heating, added, _ = heating_to_compare(declared, building, evaluation.energy)
    if heating is None:
        return {}
    extra = sum(added.values())
    return dict(heating_kwh_m2=heating + extra, heating_added_kwh_m2=extra)


def _energy_values(evaluation, baseline):
    energy = evaluation.energy
    delivered = energy.annual_delivered_energy_kwh
    before = (
        baseline.energy.annual_delivered_energy_kwh if baseline is not None else None
    )
    return dict(
        energy_boundary=energy.boundary,
        delivered_kwh=delivered,
        delivered_kwh_m2=energy.annual_delivered_energy_kwh_m2,
        delivered_by_carrier=dict(energy.delivered_by_carrier)
        if energy.complete
        else None,
        # Zero is a result here: a complete building buys none of that carrier.
        **{
            column: energy.delivered_by_carrier.get(carrier, 0.0)
            if energy.complete
            else None
            for carrier, column in CARRIER_COLUMNS.items()
        },
        space_heating_kwh=energy.scalars.get("space_heating_carrier_input_kwh")
        if energy.complete
        else None,
        energy_saving_kwh=None
        if delivered is None or before is None or evaluation is baseline
        else before - delivered,
        evaluation_id=evaluation.id,
    )


def _finish(row, plan, building, evaluations):
    """Set the row status, shared assumptions and a provenance identity."""
    settings_id = row.pop("settings_id", None)
    row["package_id"] = next(
        (
            getattr(package, "package_id", None)
            for package in plan.packages
            if package.name == row["package"]
        ),
        None,
    )
    incomplete = [k for k, v in row["coverage"].items() if v == "incomplete"]
    if row["status"] not in {"not applicable", "not ready", "failed"}:
        row["status"] = "incomplete" if incomplete or row["missing"] else "complete"
    row["assumptions"] = tuple(
        dict.fromkeys(
            (
                *plan.building_assumptions.get(building.identifier, ()),
                *plan.assumptions,
                *row["assumptions"],
            )
        )
    )
    if plan.engine == "energyplus" and row["delivered_kwh"] is not None:
        row["limits"] = ("one-year Kiva ground", *row["limits"])
    row["provenance_id"] = identity(
        dict(
            building=building.identifier,
            package=row["package"],
            stage=row["stage"],
            engine=plan.engine,
            states=[e.state_id for e in evaluations],
            energy=[e.energy_id for e in evaluations],
            settings=settings_id,
            implementation={
                name: implementation_identity(name)
                for name in ("epsm", "epsm_core", "epsm_data", "epsm_lca")
            },
        )
    )[:16]
    return row


def evaluate_building(building, plan):
    """Rows for one building: its baseline, then every package and stage.

    A building that is not ready, a package that does not apply and a failed
    simulation each give rows that say so; none of them stops the other buildings.
    """
    weather = _weather(plan)
    renovations = plan.renovations or _catalogues()[1]
    directory = Path(plan.directory) if plan.directory else None
    readiness = readiness_with_weather(building, plan.engine, weather)
    if not readiness.ready:
        reasons = tuple(
            [f"Missing input: {m}" for m in readiness.missing]
            + [f"Not supported by {plan.engine}: {u}" for u in readiness.unsupported]
        )
        return [
            _finish(
                _empty_row(
                    building,
                    name,
                    stage,
                    stage_name,
                    year,
                    plan,
                    status="not ready",
                    missing=reasons,
                ),
                plan,
                building,
                (),
            )
            for name, stage, stage_name, year in _labels(plan)
        ]

    building, notes = _with_existing_equipment(building, renovations, plan)
    if plan.ground_fallback is not None:
        # Chosen once, so that every package is compared on the same ground model.
        settings, ground_note = ground_settings(
            building, plan.engine_options["settings"], plan.ground_fallback, weather
        )
        if ground_note:
            notes = (*notes, f"Check: {ground_note}")
            plan = replace(
                plan, engine_options={**plan.engine_options, "settings": settings}
            )
    if notes:
        noted = dict(plan.building_assumptions)
        noted[building.identifier] = (
            *noted.get(building.identifier, ()),
            *notes,
        )
        plan = replace(plan, building_assumptions=noted)

    reuse = {}
    if plan.engine == "epsm_rc" and "preparation_cache" not in plan.engine_options:
        # States and buildings share weather and solar preparation, which RC
        # would otherwise parse again for every run.
        reuse = {"preparation_cache": _rc_preparation_cache()}

    def simulate(state):
        return state.simulate(
            engine=plan.engine,
            weather=weather,
            directory=directory,
            **plan.engine_options,
            **reuse,
        )

    try:
        baseline = simulate(building)
    except (FileNotFoundError, ImportError):
        raise  # a missing engine or file concerns the whole run, not this building
    except Exception as error:  # one failed building must not stop a portfolio
        logger.exception(
            "Baseline simulation failed",
            extra={
                "epsm_event": "evaluate.baseline.failed",
                "epsm_context": {"building_id": building.identifier},
            },
        )
        reason = (f"Baseline simulation failed: {type(error).__name__}: {error}",)
        return [
            _finish(
                _empty_row(
                    building,
                    name,
                    stage,
                    stage_name,
                    year,
                    plan,
                    status="failed",
                    missing=reason,
                ),
                plan,
                building,
                (),
            )
            for name, stage, stage_name, year in _labels(plan)
        ]
    rows = []
    declared = (building._source_record or {}).get("declared_energy")
    epc = (
        {}
        if declared is None
        else {"epc": compare_with_declaration(declared, building, baseline.energy)}
    )
    assessed = _assess(building, [baseline], plan, ())[0]
    rows.append(
        _finish(
            _empty_row(
                building,
                BASELINE,
                0,
                "Existing building",
                plan.start_year,
                plan,
                **_energy_values(baseline, None),
                **_heating_values(building, baseline),
                **assessed,
                **epc,
            ),
            plan,
            building,
            [baseline],
        )
    )
    design = plan.design_outdoor_temperature_c
    for package in plan.packages:
        state, evaluations, step_rows, stage_years = building, [baseline], [], []
        states, failed = [building], None
        for number, (year, part) in enumerate(package.stages, 1):
            dated = year if year is not None else plan.start_year
            row = _empty_row(building, package.name, number, part.name, dated, plan)
            if failed is None:
                applied = part.apply(
                    state,
                    renovations=renovations,
                    year=dated,
                    design_outdoor_temperature_c=design,
                )
                row["not_applicable"] = applied.not_applicable
                if applied.building is None:
                    row["status"] = "not applicable"
                    row["missing"] = (
                        "No measure of this stage applies to the building",
                    )
                else:
                    try:
                        evaluations.append(simulate(applied.building))
                        state = applied.building
                        states.append(state)
                        stage_years.append(dated)
                        row["core_step"] = len(evaluations) - 1
                    except Exception as error:
                        logger.exception(
                            "Package simulation failed",
                            extra={
                                "epsm_event": "evaluate.package.failed",
                                "epsm_context": {"building_id": building.identifier},
                            },
                        )
                        failed = f"Simulation failed: {type(error).__name__}: {error}"
            if failed is not None:
                row["status"], row["missing"] = "failed", (failed,)
            step_rows.append(row)
        if len(evaluations) > 1:
            years = [y for y in stage_years if y is not None]
            assessed = _assess(
                state,
                evaluations,
                plan,
                years if len(years) == len(stage_years) else (),
                found=building,
                lives=_authored_lives(package),
            )
        for row in step_rows:
            step = row.pop("core_step", None)
            if step is not None:
                row.update(_energy_values(evaluations[step], baseline))
                row.update(_heating_values(states[step], evaluations[step]))
                extra = assessed[step]
                row["assumptions"] = extra.pop("assumptions")
                row.update(extra)
                used = evaluations[: step + 1]
            else:
                used = ()
            rows.append(_finish(row, plan, building, used))
    return rows


def _with_existing_equipment(building, renovations, plan):
    """The building with the heat generator and ventilation unit it already has.

    A heat-pump or ventilation measure then records what it takes out, so the
    removal is counted and priced, and the baseline counts the replacements of
    the equipment it keeps. Equipment is inventory only; the simulated model is
    the same. Returns the building and one sentence for each piece left out.
    """
    from epsm_core.measures import (
        HEAT_GENERATOR_FAMILIES,
        VENTILATION_FAMILIES,
        existing_equipment,
        with_existing_equipment,
    )

    families = {*HEAT_GENERATOR_FAMILIES, *VENTILATION_FAMILIES}
    if building.stages or any(i.family in families for i in building.installations):
        return building, ()  # the caller already recorded what the building has
    options = dict(design_outdoor_temperature_c=plan.design_outdoor_temperature_c)
    installations, notes = existing_equipment(building, renovations, **options)
    if not installations:
        return building, notes
    return with_existing_equipment(building, renovations, **options), notes


def _labels(plan):
    yield BASELINE, 0, "Existing building", plan.start_year
    for package in plan.packages:
        for number, (year, part) in enumerate(package.stages, 1):
            yield (
                package.name,
                number,
                part.name,
                plan.start_year if year is None else year,
            )


def _worker(payload):
    """Evaluate one portable building in a worker process."""
    from .building import Building

    data, plan = payload
    return evaluate_building(Building.from_dict(data), plan)


def evaluate(
    buildings,
    packages,
    *,
    weather,
    engine="rc",
    period=DEFAULT_PERIOD,
    prices=None,
    factors=None,
    discount_rate=0.03,
    price_year=None,
    workers=1,
    replacements=True,
    currency="SEK",
    design_outdoor_temperature_c=None,
    directory=None,
    engine_options=None,
    renovations=None,
    assessment=None,
    assumptions=None,
    skipped=(),
    groups=None,
    progress=None,
):
    """Evaluate every building with every package; see ``Portfolio.evaluate``."""
    from epsm_core import Weather

    from ._progress import with_progress
    from .portfolio_results import PortfolioResults

    buildings = list(buildings)
    if isinstance(packages, (str, RenovationPackage, StagedPackage)):
        packages = [packages]
    packages = tuple(
        RenovationPackage.standard(package, renovations=renovations)
        if isinstance(package, str)
        else package
        for package in packages
    )
    for package in packages:
        if not isinstance(package, (RenovationPackage, StagedPackage)):
            raise TypeError(
                "packages are RenovationPackage or StagedPackage objects, or names of "
                f"ready-made packages, not {type(package).__name__}"
            )
    names = [package.name for package in packages]
    if len(set(names)) != len(names) or BASELINE in names:
        raise ValueError(
            f"Package names must be unique and not {BASELINE!r}; got {', '.join(names)}"
        )
    identifiers = [building.identifier for building in buildings]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Buildings need unique identifiers")
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError("workers is a positive whole number")
    if isinstance(discount_rate, bool) or not 0 <= discount_rate < 1:
        raise ValueError("discount_rate is a real annual rate, such as 0.03 for 3 %")
    start_year, years = _period(period)
    for package in packages:
        for year, _ in package.stages:
            if year is None:
                continue
            if not start_year <= year < start_year + years:
                raise ValueError(
                    f"{package.name!r}: stage year {year} is outside the period "
                    f"{start_year}-{start_year + years - 1}"
                )
    key = engine_name(engine)
    options, engine_assumptions = resolve_engine_options(key, engine_options)
    if not isinstance(weather, Weather):
        weather = Weather.from_epw(weather)
    if renovations is None:
        renovations = _catalogues()[1]
        chosen = None
    else:
        chosen = renovations
    for package in packages:
        package.check(renovations)
        for _, part in package.stages:
            if part.catalogue(renovations) is not renovations:
                renovations = chosen = part.catalogue(renovations)
    shared = list(engine_assumptions)
    given_design = design_outdoor_temperature_c is not None
    if design_outdoor_temperature_c is None:
        design_outdoor_temperature_c = design_temperature_from_weather(weather)
    if design_outdoor_temperature_c is not None and not given_design:
        shared.append(
            f"Design outdoor temperature {design_outdoor_temperature_c} °C for sizing "
            "heat generators: the lowest daily mean in the weather file, not the "
            "site's DVUT"
        )
    price_year, note = _price_year(price_year)
    if note:
        shared.append(note)
    # Run files carry building identifiers, so they never land in the working folder
    # unless the caller chose it.
    directory = mkdtemp(prefix="epsm-") if directory is None else directory
    plan = Plan(
        packages=packages,
        engine=key,
        engine_options=options,
        ground_fallback=fallback_settings(key, engine_options),
        weather_path=str(weather.path),
        weather_year=weather.climate.calendar_year,
        start_year=start_year,
        years=years,
        factors=factors,
        prices=prices,
        currency=currency,
        discount_rate=float(discount_rate),
        price_year=price_year,
        replacements=bool(replacements),
        design_outdoor_temperature_c=design_outdoor_temperature_c,
        directory=str(directory),
        renovations=chosen,
        assessment=dict(assessment or {}),
        assumptions=tuple(shared),
        building_assumptions=dict(assumptions or {}),
    )
    if workers == 1 or len(buildings) < 2:
        per_building = with_progress(
            (evaluate_building(building, plan) for building in buildings),
            len(buildings),
            progress,
        )
    else:
        from concurrent.futures import ProcessPoolExecutor
        from concurrent.futures.process import BrokenProcessPool

        payloads = [(building.to_dict(), plan) for building in buildings]
        try:
            with ProcessPoolExecutor(max_workers=min(workers, len(buildings))) as pool:
                per_building = with_progress(
                    pool.map(_worker, payloads), len(buildings), progress
                )
        except BrokenProcessPool as error:
            raise RuntimeError(
                "The parallel processes stopped before they were done. In a script, put "
                'the code that calls evaluate() under if __name__ == "__main__":. If it '
                "is there already, the computer may have run out of memory: use fewer "
                "workers."
            ) from error
    results = PortfolioResults(
        [row for group in per_building for row in group],
        settings=dict(
            engine=key,
            period_years=years,
            start_year=start_year,
            discount_rate=plan.discount_rate,
            price_year=price_year,
            currency=currency,
            replacements=plan.replacements,
            weather=_weather_settings(weather, buildings),
            **({"skipped": [dict(item) for item in skipped]} if skipped else {}),
            **({"groups": dict(groups)} if groups else {}),
        ),
        directory=directory,
    )
    by_measure = {}
    for building, package, reason in results.measures_left_out:
        by_measure.setdefault((package, reason.split(":")[0]), []).append(building)
    for (package, measure), names in by_measure.items():
        logger.warning(
            "Package %r was applied without %s on %d of %d buildings, where it does "
            "not fit; results.measures_left_out gives the reasons",
            package,
            measure,
            len(set(names)),
            len(buildings),
        )
    return results


def _weather_settings(weather, buildings):
    """The weather as results state it, without the place when buildings have own names.

    A file name, a weather source or coordinates would show where a study is whose
    building identifiers were replaced with ``from_stock(labels=...)``.
    """
    sources = [
        (b.identifier, (b._source_record or {}).get("building_id")) for b in buildings
    ]
    if all(source is None or str(source) == name for name, source in sources):
        return weather.to_dict()
    return {
        "calendar_year": weather.climate.calendar_year,
        "weather_sha256": weather.sha256,
        "note": "file name, source and coordinates left out because buildings have own names",
    }


def _price_year(price_year):
    """The price year for cost estimates and the assumption that states it.

    Data's construction cost indices move each estimate from its own price year.
    The latest index year is used when none is given. An installed epsm_data
    without indices leaves the estimates at their own price years.
    """
    try:
        from epsm_data.lifecycle import load_cost_indices
    except ImportError:
        if price_year is not None:
            raise ValueError(
                "price_year needs the cost indices of a newer epsm_data"
            ) from None
        return None, None
    series = load_cost_indices().get("total", "multi_family")
    first, latest = min(series.years), max(series.years)
    if price_year is None:
        price_year = latest
    if isinstance(price_year, bool) or not isinstance(price_year, int):
        raise ValueError("price_year is a calendar year, such as 2026")
    if not first <= price_year <= latest:
        raise ValueError(
            f"price_year must be between {first} and {latest}, the years of Data's "
            f"cost indices; got {price_year}"
        )
    provisional = (
        " (provisional index)" if price_year in series.provisional_years else ""
    )
    return price_year, (
        f"Cost estimates moved to {price_year} prices{provisional} with Data's "
        "construction cost indices for multi-family buildings; energy prices are "
        "used as given"
    )
