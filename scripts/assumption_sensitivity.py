# SPDX-License-Identifier: MIT
"""How much each large or medium assumption moves results: a one-at-a-time sensitivity.

Usage: python scripts/assumption_sensitivity.py [--json out.json]

Three archetype buildings in Gothenburg weather (a 1975 house, a 1955 block and a
1990 block) are evaluated with RC against three standard packages. Each assumption
listed on docs/trust.md as large or medium is changed on its own to a plausible
alternative, and the script reports the change in delivered energy per m², the
baseline's carbon total and global cost, and the same totals for the packages,
against the reference run. It also says whether the package that is cheapest over the
period changes. The script needs epsm with its RC extra and takes a few minutes.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from importlib.resources import files

PERIOD = (2027, 2056)
PACKAGES = ("envelope", "windows_ftx", "heat_pump")
BUILDINGS = (
    dict(
        identifier="house_1975",
        footprint=(12, 9),
        category="single_family",
        construction_year=1975,
        storeys=2,
    ),
    dict(
        identifier="block_1955",
        footprint=(30, 12),
        category="multi_family",
        construction_year=1955,
        storeys=3,
    ),
    dict(
        identifier="block_1990",
        footprint=(30, 12),
        category="multi_family",
        construction_year=1990,
        storeys=3,
    ),
)
STOREY_HEIGHT_M = 2.8
METRICS = (
    ("delivered_kwh_m2", "Baseline", "delivered energy per m²"),
    ("carbon_total_kgco2e", "Baseline", "baseline carbon total"),
    ("global_cost", "Baseline", "baseline global cost"),
    ("carbon_total_kgco2e", "package", "package carbon total"),
    ("global_cost", "package", "package global cost"),
)


def _weather():
    from epsm_core import Weather

    return Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")


def _build(spec, **changes):
    from epsm_core import Footprint

    from epsm.portfolio import building_from_archetype

    spec = {**spec, **changes}
    width, depth = spec.pop("footprint")
    building, _ = building_from_archetype(
        Footprint.rectangle(width, depth), storey_height_m=STOREY_HEIGHT_M, **spec
    )
    return building


def _set_heating(building, **values):
    heating = building.hvac.delivery.heating.model_copy(update=values)
    delivery = building.hvac.delivery.model_copy(update={"heating": heating})
    building.hvac = building.hvac.with_changes(delivery=delivery)
    return building


def _set_airflow(building, **values):
    building.hvac = building.hvac.with_changes(
        airflow=building.hvac.airflow.model_copy(update=values)
    )
    return building


def _set_facade(building, **values):
    building.facade = building.facade.model_copy(update=values)
    return building


def _scale_cop(building, factor):
    cop = building.hvac.delivery.heating.heat_pump_cop
    scaled = cop.model_copy(update={"values": tuple(v * factor for v in cop.values)})
    return _set_heating(building, heat_pump_cop=scaled)


def _evaluate(buildings, weather, **options):
    import epsm

    packages = [epsm.RenovationPackage.standard(name) for name in PACKAGES]
    results = epsm.Portfolio(buildings, weather=weather).evaluate(
        packages, engine="rc", period=PERIOD, **options
    )
    return results.rows


def _variants():
    """(assumption, alternative, buildings or None for the reference set, evaluate options)."""

    def each(**changes):
        return [_build(spec, **changes) for spec in BUILDINGS]

    def edited(edit, **changes):
        return [edit(_build(spec, **changes)) for spec in BUILDINGS]

    outline = {spec["identifier"]: None for spec in BUILDINGS}
    for spec in BUILDINGS:
        outline[spec["identifier"]] = _build(spec).geometry.conditioned_floor_area_m2

    yield (
        "Ventilation system from the era default",
        "F where the default is S",
        [_build(s, ventilation="F") for s in BUILDINGS],
        {},
    )
    yield (
        "Ventilation system from the era default",
        "FTX instead of the default",
        each(ventilation="FTX"),
        {},
    )
    for recovery in (0.6, 0.75, 0.8):
        yield (
            "FTX heat recovery (reference: FTX as observed)",
            f"recovery {recovery:g}",
            edited(
                lambda b, r=recovery: _set_airflow(
                    b, sensible_recovery_effectiveness=r
                ),
                ventilation="FTX",
            ),
            {"reference": "ftx"},
        )
    for share in (0.80, 0.95):
        yield (
            "Atemp as 88 % of the outline floor area",
            f"{share:.0%} of the outline",
            [_build(s, atemp_m2=share * outline[s["identifier"]]) for s in BUILDINGS],
            {},
        )
    for factor in (0.8, 1.2):
        yield (
            "Heat pump seasonal COP (reference: heat pump heating)",
            f"COP × {factor:g}",
            edited(lambda b, f=factor: _scale_cop(b, f), heating="heat_pump"),
            {"reference": "heat_pump"},
        )
    for efficiency in (0.75, 0.95):
        yield (
            "Fuel boiler efficiency (reference: fuel heating)",
            f"efficiency {efficiency:g}",
            edited(
                lambda b, e=efficiency: _set_heating(b, efficiency=e), heating="fuel"
            ),
            {"reference": "fuel"},
        )
    for rate in (0.0, 0.05):
        yield "Discount rate 3 % real", f"{rate:.0%}", None, {"discount_rate": rate}
    for name in ("globalt_miljoperspektiv", "regional_forsorjning"):
        yield (
            "Climate factors held constant",
            f"Energimyndigheten scenario {name}",
            None,
            {"factors": name},
        )
    for factor in (0.75, 1.25):
        yield (
            "Energy prices held constant",
            f"prices × {factor:g}",
            None,
            {"prices": "scaled", "price_factor": factor},
        )
    for factor in (0.7, 1.3):
        yield (
            "Fan power at Boverket's ceiling (reference: F ventilation)",
            f"fan power × {factor:g}",
            edited(
                lambda b, f=factor: _set_heating(
                    b,
                    specific_fan_power_w_per_l_s=b.hvac.delivery.heating.specific_fan_power_w_per_l_s
                    * f,
                ),
                ventilation="F",
            ),
            {"reference": "fans"},
        )
    yield (
        "Sveby occupant solar shading",
        "0.71 for every building",
        edited(lambda b: _set_facade(b, solar_shading_factor=0.71)),
        {},
    )
    yield (
        "Sveby occupant solar shading",
        "1.0 for every building",
        edited(lambda b: _set_facade(b, solar_shading_factor=1.0)),
        {},
    )
    for temperature in (-8.0, -16.0):
        yield (
            "Design outdoor temperature from the weather file",
            f"{temperature:g} °C",
            None,
            {"design_outdoor_temperature_c": temperature},
        )
    for delta in (-0.05, 0.05):
        yield (
            "Window share of the facade",
            f"{delta:+.2f}",
            edited(
                lambda b, d=delta: _set_facade(
                    b,
                    default_wwr=b.facade.default_wwr + d,
                    overrides=tuple(
                        o.model_copy(update={"wwr": o.wwr + d})
                        for o in b.facade.overrides
                    ),
                )
            ),
            {},
        )


def _constant_prices(factor):
    from epsm_data.lifecycle import load_carrier_scenarios

    from epsm.evaluate import _SCENARIO_CARRIERS

    scenarios = load_carrier_scenarios()
    prices = {}
    for carrier, data_name in _SCENARIO_CARRIERS.items():
        try:
            trajectory = scenarios.get(data_name, "price", "constant")
        except (LookupError, ValueError):
            continue
        prices[carrier] = float(trajectory.values[0]) * factor
    return prices


def _cost_model_spread(rows, spread):
    """Global cost change if every investment and replacement price is off by ``spread``.

    The cost model is linear in its prices, so this is read off the reference rows
    (present values of investment and replacements) instead of a second run.
    """
    changes = {"baseline global cost": [], "package global cost": []}
    for (building, package), row in rows.items():
        cost = row.get("global_cost")
        priced = [
            row.get("investment_present_value"),
            row.get("replacement_present_value"),
        ]
        if not cost or any(value is None for value in priced):
            continue
        label = (
            "baseline global cost" if package == "Baseline" else "package global cost"
        )
        changes[label].append(100.0 * spread * sum(priced) / cost)
    print(
        f"Cost model prices ±{spread:.0%} | "
        + " | ".join(
            f"{label}: ±{min(v):.1f}..{max(v):.1f} %"
            for label, v in changes.items()
            if v
        ),
        flush=True,
    )
    return dict(
        assumption="Cost model not calibrated",
        alternative=f"prices ±{spread:.0%}",
        changes={
            label: (min(v), max(v)) if v else None for label, v in changes.items()
        },
        cheapest_package_changes=None,
    )


def _index(rows):
    return {(row["building"], row["package"]): row for row in rows}


def _change(new, old):
    if new is None or old in (None, 0) or isinstance(new, str):
        return None
    if isinstance(new, float) and math.isnan(new):
        return None
    return 100.0 * (new - old) / abs(old)


def _cheapest(rows):
    best = {}
    for row in rows:
        if row["package"] == "Baseline" or row.get("stage", 1) != 1:
            continue
        cost = row.get("global_cost")
        if cost is None:
            continue
        key = row["building"]
        if key not in best or cost < best[key][1]:
            best[key] = (row["package"], cost)
    return {key: value[0] for key, value in best.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", help="also write the raw changes to this file")
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    weather = _weather()
    references = {
        None: [_build(s) for s in BUILDINGS],
        "ftx": [_build(s, ventilation="FTX") for s in BUILDINGS],
        "heat_pump": [_build(s, heating="heat_pump") for s in BUILDINGS],
        "fuel": [_build(s, heating="fuel") for s in BUILDINGS],
        "fans": [_build(s, ventilation="F") for s in BUILDINGS],
    }
    reference_rows = {
        key: _index(_evaluate(b, weather)) for key, b in references.items()
    }
    report = [_cost_model_spread(reference_rows[None], 0.3)]
    for assumption, alternative, buildings, options in _variants():
        options = dict(options)
        reference = options.pop("reference", None)
        if options.get("prices") == "scaled":
            options.pop("prices")
            options["prices"] = _constant_prices(options.pop("price_factor"))
        base = reference_rows[reference]
        rows = _index(_evaluate(buildings or references[reference], weather, **options))
        changes = {}
        for metric, scope, label in METRICS:
            values = [
                _change(row.get(metric), base[key].get(metric))
                for key, row in rows.items()
                if (scope == "Baseline") == (key[1] == "Baseline") and key in base
            ]
            values = [v for v in values if v is not None]
            changes[label] = (min(values), max(values)) if values else None
        ranking = _cheapest(rows.values()) != _cheapest(base.values())
        report.append(
            dict(
                assumption=assumption,
                alternative=alternative,
                changes=changes,
                cheapest_package_changes=ranking,
            )
        )
        print(
            f"{assumption} | {alternative} | "
            + " | ".join(
                "-" if span is None else f"{span[0]:+.1f}..{span[1]:+.1f} %"
                for span in changes.values()
            )
            + f" | ranking {'changes' if ranking else 'same'}",
            flush=True,
        )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)


if __name__ == "__main__":
    main()
