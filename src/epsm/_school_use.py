"""How schools and preschools are used: the profile, its explanation and the calendar.

The values and their reasons are in epsm_data, ``load_standard_record("school_day_v1")``.
Both routes to a building, from an archetype and from a record, use these functions.
"""

from datetime import date, timedelta

#: Options for school buildings, for all buildings or for one in ``overrides``.
SCHOOL_OPTIONS = ("preschool", "night_setpoint_c", "closed_setpoint_c", "systems_run")
SYSTEMS_RUN = ("school_days", "weekdays")


def spread_weekdays(year, count):
    """``count`` weekdays spread evenly over ``year``, as ISO dates.

    The calendar of an office, which has no holidays of its own. It lives here so
    that the archetype route needs no database package.
    """
    current = date(year, 1, 1)
    weekdays = []
    while current.year == year:
        if current.weekday() < 5:
            weekdays.append(current.isoformat())
        current += timedelta(days=1)
    if len(weekdays) < count:
        raise ValueError("Not enough weekdays for the normal-use calendar")
    return tuple(
        weekdays[round(i * (len(weekdays) - 1) / (count - 1))] for i in range(count)
    )


def _setpoints(options):
    return {
        name: options[name]
        for name in ("night_setpoint_c", "closed_setpoint_c")
        if options.get(name) is not None
    }


def check_school_options(options):
    """Refuse a wrong value once, before any building is made."""
    if options.get("preschool") not in (None, True, False):
        raise ValueError(f"preschool is True or False; got {options['preschool']!r}")
    if options.get("systems_run") not in (None, *SYSTEMS_RUN):
        raise ValueError(
            "systems_run is 'school_days' (heating and ventilation follow the school) or "
            f"'weekdays' (a timer that runs in the breaks too); got {options['systems_run']!r}"
        )
    if _setpoints(options):
        from epsm_data.profiles import select_operating_profile

        select_operating_profile("school", **_setpoints(options))


def use_profile(category, standard="sveby", era=None, options=None):
    """Data's operating profile, with the school options where they apply."""
    from epsm_data.profiles import select_operating_profile

    if standard == "sveby":
        era = None  # Sveby's normal use is the same for every era
    if category != "school":
        return select_operating_profile(category, standard=standard, era=era)
    options = options or {}
    return select_operating_profile(
        "preschool" if options.get("preschool") else "school",
        standard=standard,
        era=era,
        **_setpoints(options),
    )


def use_notes(profile, standard="sveby"):
    """What the profile assumes about the use, beyond Sveby's normal use."""
    use = profile.values["use"]
    given = "night_setpoint_c" in use or "closed_setpoint_c" in use
    count = (
        given + ({"measured": 1}.get(standard, 0)) + ("school_day" in profile.values)
    )
    return profile.notes[-count:] if count else ()


def school_calendar(profile, year, active_dates=None, options=None):
    """The days a school is open, and sentences that say where they come from."""
    from epsm_data.swedish_calendar import school_days, swedish_active_dates

    year = int(year)
    kind = profile.values["building_use"]
    count = profile.values["reference_active_days"]
    if active_dates is not None:
        days = tuple(active_dates)
        source = "given by the user"
        note = f"In use on the {len(days)} days given"
    elif "school_day" in profile.values:
        days = school_days(year, kind)
        source = f"assumed: a typical Swedish {kind} calendar, {len(days)} days"
        note = f"Days in use are {source}; active_dates= sets your own"
    else:
        days = swedish_active_dates(year, count, kind)
        source = (
            f"assumed: Sveby's {count} weekdays, closed on public holidays, between "
            "Christmas and Epiphany and in the summer"
        )
        note = f"Days in use are {source}; active_dates= sets your own"
    calendar = {
        "calendar_year": year,
        "active_dates": tuple(str(day) for day in days),
        "calendar_source": source,
        # Core checks Sveby's number of days only where a calendar claims to follow it.
        "normal_use": "school_day" not in profile.values and len(days) == count,
    }
    notes = [note]
    if (options or {}).get("systems_run") == "weekdays":
        every_day = (date(year, 1, 1) + timedelta(days=n) for n in range(366))
        calendar["system_dates"] = tuple(
            day.isoformat()
            for day in every_day
            if day.year == year and day.weekday() < 5
        )
        notes.append(
            "Heating and ventilation follow a timer that runs every weekday, also when "
            "the school is closed"
        )
    return calendar, tuple(notes)
