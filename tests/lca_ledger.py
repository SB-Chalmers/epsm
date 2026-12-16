# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""An independent recomputation of renovation climate impact and life-cycle cost.

Nothing here is imported from ``epsm_lca``. ``Sources`` reads the raw files that
``epsm_data`` ships (Boverket's climate database, the end-of-life table, the
renovation catalogue, service lives and carrier scenarios), and ``recompute``
applies the textbook formulas to them:

- A1-A3, A4, A5.1: installed quantity x factor (EN 15978)
- C1-C4: removed quantity x factor
- B4: (A + C of the part) for each replacement, at installation + k x life,
  while the part is in the building and the period has not ended
- B6: for each year, the kWh of the state in use x that year's factor
- present value: amount / (1 + r)^t, and the annuity (1 - (1 + r)^-n) / r
- residual value: price x remaining life / life, discounted from the end of
  the period (EN 15459)

``case_from`` turns what ``evaluate()`` hands to the LCA into plain inputs:
Core's material flows and quantities, the years, the energy per state and the
unit prices. It reads no LCA result.
"""

import json
from importlib.resources import files

A_MODULES = ("A1A3", "A4", "A5.1")
C_MODULES = ("C1", "C2", "C3", "C4")
#: Component kind of the equipment evaluate() records on a building.
EQUIPMENT = {
    "heat_generator.district_heating_substation": "district_heating_substation",
    "heat_generator.electric_boiler": "boiler",
    "heat_generator.boiler_oil": "boiler",
    "heat_generator.boiler_gas": "boiler",
    "heat_generator.boiler_biomass": "boiler",
    "heat_pump.air_water_unit": "heat_pump",
    "fan.exhaust_300": "ventilation_unit",
    "ahu.ftx_300": "ventilation_unit",
}


class Sources:
    """The raw source files of the installed epsm_data."""

    def __init__(self):
        datasets = files("epsm_data") / "datasets"

        def load(name):
            return json.loads((datasets / name).read_text(encoding="utf-8"))

        self.boverket = {
            str(r["ResourceId"]): r for r in load("sources/boverket.json")["Resources"]
        }
        end_of_life = load("lifecycle/end_of_life.json")
        self.c1 = end_of_life["common"]["C1"]["value_kgco2e_per_kg"]
        self.c2 = end_of_life["common"]["C2"]["value_kgco2e_per_kg"]
        self.c3_c4 = {}
        for entry in end_of_life["factors"]:
            for key in (entry["boverket_id"], *(entry.get("also_for") or ())):
                self.c3_c4[key] = (entry["c3_kgco2e_per_kg"], entry["c4_kgco2e_per_kg"])
        catalogue = load("renovation/catalogue.json")
        self.candidates = {c["candidate_id"]: c for c in catalogue["candidates"]}
        self.products = {
            p["product_id"]: p
            for c in catalogue["candidates"]
            for p in c.get("products", ())
        }
        self.lives = {
            s["component"]: s["service_life_years"]
            for s in load("lifecycle/service_lives.json")["service_lives"]
            if s.get("eras") is None and s.get("service_life_years") is not None
        }
        self.scenarios = load("lifecycle/carrier_scenarios.json")["trajectories"]

    def yearly(self, carrier, quantity, scenario, start_year, years):
        """One value per period year; the last published year is held after it."""
        name = {"district_heat": "district_heating"}.get(carrier, carrier)
        (found,) = [
            t
            for t in self.scenarios
            if (t["carrier"], t["quantity"], t["scenario"])
            == (name, quantity, scenario)
        ]
        values = found["values"]
        if found["method"] == "constant":
            return [values[0]] * years
        first = found["first_year"]
        return [
            values[min(start_year + k - first, len(values) - 1)] for k in range(years)
        ]

    def factors(self, item):
        """``({module: kg CO2e per unit}, unit)`` for one inventoried item."""
        reference = item["ref"]
        if reference.startswith("product:"):
            record = self.products[reference.split(":", 1)[1]]["carbon_reference"]
            modules = record["modules"]
            return {m: modules[m] for m in A_MODULES + C_MODULES}, record["unit"]
        resource = self.boverket[reference]
        (per_kg,) = [
            {v["DataModuleCode"]: v["Value"] for v in data["DataValueItems"]}
            for data in resource["DataItems"]
            if data["PropertyCode"] == "GWP-GHG AR4"
            and data["PropertyUnitCode"] == "kg CO2 eq./kg"
        ]
        conversion, unit = 1.0, "kg"
        if item["kind"] == "window":
            (conversion,) = [
                c["Value"]
                for c in resource["Conversions"]
                if c["Field"] == "Area" and c["Unit"] == "kg/m²"
            ]
            unit = "m2"
        c3, c4 = self.c3_c4[reference]
        values = {
            "A1A3": per_kg["A1-A3 Conservative"],
            "A4": per_kg["A4"],
            "A5.1": per_kg["A5.1"],
            "C1": self.c1,
            "C2": self.c2,
            "C3": c3,
            "C4": c4,
        }
        return {m: value * conversion for m, value in values.items()}, unit

    def impact(self, item, modules):
        """kg CO2e of one item for the modules named."""
        factors, unit = self.factors(item)
        return sum(item["quantity"][unit] * factors[m] for m in modules)


def _item(row):
    references = dict(row.factor_refs)
    material = getattr(row, "material", None)
    carbon = getattr(material, "embodied_carbon", None)
    if references.get("carbon_reference_id", "").startswith("epsm-derived:"):
        reference = "product:" + references["carbon_reference_id"].split(":", 1)[1]
    elif carbon is not None:
        reference = str(carbon.resource_id)
    else:
        reference = references["boverket_id"]
    return {
        "occurrence": row.occurrence_id,
        "kind": row.kind,
        "ref": reference,
        "quantity": {
            "kg": row.mass_kg,
            "m2": row.area_m2,
            "kW": getattr(row, "capacity_kw", None),
            "item": row.count,
        },
    }


def case_from(final, settings, cost_settings, energy, scenario="constant"):
    """Plain inputs of one pathway, from what ``evaluate()`` passes to the LCA."""
    stages = tuple(final.stages)
    baseline = stages[0].before if stages else final.snapshot()
    existing = []
    for row in baseline.quantities():
        component = "window" if row.kind == "window" else EQUIPMENT.get(row.material_id)
        if component is None:
            continue
        entry = _item(row) | {"component": component}
        price = cost_settings.existing_prices[component]
        entry["price"] = price.rate * entry["quantity"][price.unit]
        existing.append(entry)
    steps = []
    for stage in stages:
        installed_by = dict(stage.installed_by)
        prices = {}
        for quantities in stage.quantities:
            estimate = cost_settings.estimates.get(quantities.candidate_id)
            if estimate is not None and estimate.items:
                drivers = dict(quantities.drivers)
                prices[quantities.candidate_id] = sum(
                    line.rate * drivers[line.driver] for line in estimate.items
                )
        removal = 0.0
        for row in stage.material_flows.removed:
            price = cost_settings.removal_prices.get(row.material_id)
            if price is not None:
                removal += price.rate * _item(row)["quantity"][price.unit]
        steps.append(
            {
                "installed": [
                    _item(row) | {"measure": installed_by[row.occurrence_id]}
                    for row in stage.material_flows.installed
                ],
                "removed": [_item(row) for row in stage.material_flows.removed],
                "prices": prices,
                "removal": removal,
            }
        )
    start = settings.start_year
    return {
        "period": int(settings.period_years),
        "start_year": start,
        "stage_years": list(settings.stage_years) or [start] * len(stages),
        "discount_rate": cost_settings.discount_rate,
        "construction_year": settings.existing.construction_year,
        "scenario": scenario,
        "existing": existing,
        "stages": steps,
        "energy": {step: dict(e.delivered_by_carrier) for step, e in energy.items()},
    }


def _times(first, life, until):
    """first, first + life, ... while before ``until``."""
    times = []
    while first < until - 1e-9:
        times.append(first)
        first += life
    return times


def _annuity(rate, years):
    return years if rate == 0 else (1 - (1 + rate) ** -years) / rate


def recompute(sources, case):
    """One row per step (0 is the baseline): the pathway through that step."""
    period, start, rate = case["period"], case["start_year"], case["discount_rate"]
    offsets = [0] + [year - start for year in case["stage_years"]]
    rows = []
    for count in range(len(case["stages"]) + 1):
        stages = case["stages"][:count]
        row = {"step": count}
        # Materials: every step so far, counted once and never discounted.
        row["A1-A5"] = sum(
            sources.impact(i, A_MODULES) for s in stages for i in s["installed"]
        )
        row["C"] = sum(
            sources.impact(i, C_MODULES) for s in stages for i in s["removed"]
        )
        # When each part leaves the building on this pathway.
        gone = {
            i["occurrence"]: offsets[k]
            for k, s in enumerate(stages, 1)
            for i in s["removed"]
        }
        carbon = bought = residual = 0.0
        replaced = {}  # time in years -> carbon of the replacements made then
        # What the building already has: aged from the construction year and
        # taken to have been replaced on schedule since then.
        age = start - case["construction_year"]
        for item in case["existing"]:
            life = sources.lives[item["component"]]
            first = life - age if age < life else (life - age % life) % life
            times = _times(first, life, gone.get(item["occurrence"], period))
            again = sources.impact(item, A_MODULES + C_MODULES)
            carbon += len(times) * again
            for t in times:
                replaced[t] = replaced.get(t, 0.0) + again
            bought += sum(item["price"] / (1 + rate) ** t for t in times)
            if times and item["occurrence"] not in gone:
                left = max(times[-1] + life - period, 0) / life
                residual += item["price"] * left / (1 + rate) ** period
        # Renovation work: replaced from its own installation year.
        for k, stage in enumerate(stages, 1):
            for item in stage["installed"]:
                life = sources.candidates[item["measure"]]["service_life_years"]
                until = gone.get(item["occurrence"], period)
                times = _times(offsets[k] + life, life, until)
                again = sources.impact(item, A_MODULES + C_MODULES)
                carbon += len(times) * again
                for t in times:
                    replaced[t] = replaced.get(t, 0.0) + again
            for measure, price in stage["prices"].items():
                life = sources.candidates[measure]["service_life_years"]
                own = [
                    i["occurrence"]
                    for i in stage["installed"]
                    if i["measure"] == measure
                ]
                removed = bool(own) and all(o in gone for o in own)
                until = max(gone[o] for o in own) if removed else period
                times = _times(offsets[k] + life, life, until)
                bought += sum(price / (1 + rate) ** t for t in times)
                if not removed:
                    last = times[-1] if times else offsets[k]
                    left = max(last + life - period, 0) / life
                    residual += price * left / (1 + rate) ** period
        row["B4"] = carbon
        # Operation: the state in use each year.
        bounds = offsets[: count + 1] + [period]
        energy_cost = 0.0
        yearly = [0.0] * period
        for state in range(count + 1):
            begin, end = bounds[state], bounds[state + 1]
            for carrier, kwh in case["energy"][state].items():
                factor = sources.yearly(
                    carrier, "climate_factor", case["scenario"], start, period
                )
                price = sources.yearly(carrier, "price", "constant", start, period)[0]
                for year in range(begin, end):
                    yearly[year] += kwh * factor[year]
                # Paid at the end of each year from begin + 1 to end.
                energy_cost += (
                    kwh * price * (_annuity(rate, end) - _annuity(rate, begin))
                )
        row["B6"] = sum(yearly)
        row["total"] = row["A1-A5"] + row["C"] + row["B4"] + row["B6"]
        invested = [sum(s["prices"].values()) + s["removal"] for s in stages]
        row["investment"] = sum(invested)
        row["investment_present_value"] = sum(
            value / (1 + rate) ** offsets[k] for k, value in enumerate(invested, 1)
        )
        row["energy_present_value"] = energy_cost
        row["replacement_present_value"] = bought
        row["residual_value"] = residual
        row["global_cost"] = (
            row["investment_present_value"] + energy_cost + bought - residual
        )
        row["_yearly"] = yearly
        row["_replaced"] = replaced
        row["_spent"] = {
            offsets[k]: sum(sources.impact(i, A_MODULES) for i in s["installed"])
            + sum(sources.impact(i, C_MODULES) for i in s["removed"])
            for k, s in enumerate(stages, 1)
        }
        rows.append(row)
    for row in rows[1:]:
        row["saving"] = rows[0]["total"] - row["total"]
        row["carbon_payback_years"] = _payback(rows[0], row, period)
    return rows


def _payback(baseline, row, period, step=1 / 1000):
    """Time from which the B6 savings so far stay at or above the carbon spent.

    Carbon spent is each step's work in its year and every replacement in its
    year, less the replacements the baseline would have made by then. Walked in
    small steps of time, not solved in closed form.
    """
    saved = spent = 0.0
    repaid = None
    outlays = [
        (1, row["_spent"]),
        (1, row["_replaced"]),
        (-1, baseline["_replaced"]),
    ]
    for index in range(int(period / step)):
        time = index * step
        for sign, events in outlays:
            for when, amount in events.items():
                if abs(when - time) < step / 2:
                    spent += sign * amount
        year = min(int(time + 1e-9), period - 1)
        saved += (baseline["_yearly"][year] - row["_yearly"][year]) * step
        if saved >= spent:
            repaid = time + step if repaid is None else repaid
        else:
            repaid = None
    return repaid
