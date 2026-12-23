"""Heating stated by an energy declaration (EPC), and a simulated value to match it.

A declaration's measured heating includes heat that a building simulation does not:
airing through windows and losses from hot-water circulation. epsm_data sources both
terms and states which building types they apply to (its ``docs/validation.md``).
This module reads the declaration from a Database record, adds those terms to the
simulated heating and never fits anything to the declared value.
"""

from __future__ import annotations

#: Building types epsm_data's validation applies airing and circulation to. The terms
#: were tested and not accepted for single-family houses and offices.
TYPES_WITH_ADDED_TERMS = ("multi_family",)
_REASONS = {
    "measurement_period_not_twelve_months": "the declared period is not twelve months",
    "not_measurement_indicated": "the declared energy is calculated, not measured",
    "invalid_heating_fields": "a declared heating value is conflicting or unreadable",
    "mixed_or_missing_carrier": "the declaration has several heating carriers, or none",
    "combined_heating_dhw_unresolved": (
        "the declaration does not separate hot water from heating"
    ),
}


def declared_energy(record):
    """What a record's own energy declaration says about heating, as plain values.

    Returns None for records that carry no declarations at all. A declaration that
    is shared between buildings, or ambiguous, gives no energy, only ``reasons``,
    because its energy can't be assigned to one building.
    """
    if not getattr(record, "certificates", ()):
        return None
    place = {
        "building_type": getattr(record.type, "value", record.type),
        "municipality_code": (record.facts or {}).get("municipality_code"),
    }
    if not record.single_building_epc:
        return {
            **place,
            "reasons": ["no single declaration covers this building alone"],
        }
    from epsm_db.epc_heating import heating_target_from_record

    target = heating_target_from_record(record)
    end = target.period_end_exclusive
    period = None
    if target.period_start is not None and end is not None:
        last = (end.year, end.month - 1) if end.month > 1 else (end.year - 1, 12)
        period = f"{target.period_start:%Y-%m} to {last[0]}-{last[1]:02d}"
    return {
        **place,
        "carrier": target.carrier,
        "period": period,
        "atemp_m2": record.atemp_m2,
        "heating_kwh": target.reported_period_heating_kwh,
        # Older epsm_db versions read the heating only.
        "hot_water_kwh": getattr(target, "reported_hot_water_kwh", None),
        "reasons": [_REASONS.get(name, name) for name in target.exclusions],
    }


def _added_terms(declared):
    """Airing and circulation in kWh/m² Atemp, or why they are unknown."""
    if declared.get("building_type") not in TYPES_WITH_ADDED_TERMS:
        return {}, None
    from epsm_data.profiles import select_epc_comparison_terms

    try:
        values = select_epc_comparison_terms(
            declared["building_type"], municipality_code=declared["municipality_code"]
        ).values
    except ValueError:
        return {}, (
            "window airing depends on the municipality, and the record has no valid "
            "municipality code"
        )
    return {
        "window_airing_kwh_m2": values["window_airing_kwh_m2_year"],
        "hot_water_circulation_kwh_m2": values["hot_water_circulation_kwh_m2_year"],
    }, None


def heating_to_compare(declared, building, energy):
    """Bought heating per m² of one state, with the terms a declaration includes.

    Returns the space heating, the added terms by name, and why the terms are
    unknown. The added terms are heat the building needs, so they pass through the
    same heating system as the simulated heat: they are divided by its efficiency
    or seasonal COP. Space heating is None when the simulation has none.
    """
    area = building.effective_load_reference_area_m2
    demand = energy.scalars.get("space_heating_demand_kwh")
    bought = energy.scalars.get("space_heating_carrier_input_kwh")
    if not energy.complete or not area or not demand or not bought:
        return None, {}, None
    terms, unknown = _added_terms(declared)
    return (
        bought / area,
        {name: value * bought / demand for name, value in terms.items()},
        unknown,
    )


def compare_with_declaration(declared, building, energy):
    """One building's declared and simulated heating per m², with the terms added."""
    reasons = list(declared["reasons"])
    atemp = declared.get("atemp_m2")
    values = {
        "declared_heating_kwh_m2": None,
        "declared_hot_water_kwh_m2": None,
        "space_heating_kwh_m2": None,
        "window_airing_kwh_m2": None,
        "hot_water_circulation_kwh_m2": None,
        "simulated_heating_kwh_m2": None,
        "difference_percent": None,
        "declared_period": declared.get("period"),
    }
    if atemp:
        for name in ("heating", "hot_water"):
            amount = declared.get(f"{name}_kwh")
            if amount is not None:
                values[f"declared_{name}_kwh_m2"] = amount / atemp
    elif "heating_kwh" in declared:
        reasons.append("the declaration has no heated area (Atemp)")

    heating, added, unknown = heating_to_compare(declared, building, energy)
    if heating is None:
        reasons.append("the simulation has no delivered heating")
    else:
        values["space_heating_kwh_m2"] = heating
        if unknown:
            reasons.append(unknown)
        else:
            values.update(added)
            values["simulated_heating_kwh_m2"] = heating + sum(added.values())

    heating = getattr(building.hvac.delivery, "heating", None)
    modelled = getattr(heating, "carrier", None)
    if declared.get("carrier") and modelled and modelled != declared["carrier"]:
        reasons.append(
            f"the declaration's heating is {declared['carrier'].replace('_', ' ')}, "
            f"the model's is {modelled.replace('_', ' ')}"
        )
    if not reasons:
        values["difference_percent"] = 100 * (
            values["simulated_heating_kwh_m2"] / values["declared_heating_kwh_m2"] - 1
        )
    return {**values, "not_compared": reasons}
