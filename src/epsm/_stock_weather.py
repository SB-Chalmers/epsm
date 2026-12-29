"""Weather for a stock, found from its records.

``Portfolio.from_stock`` uses this when no weather file is given. The place is the
centre of the buildings. The year is the calendar year that covers most of the
months in which their energy declarations were measured. smhi2epw builds the file
from SMHI's open data, or reads it from the cache folder when it was built before.
"""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

#: Farthest a building may be from the centre for one weather file to describe it.
MAX_DISTANCE_KM = 25

_OWN_FILE = "weather='site-2022.epw' uses your own file"


def weather_for_records(records, weather=None):
    """The weather for a stock, and a sentence on how it was chosen.

    Parameters
    ----------
    records : sequence of epsm_db.BuildingRecord
        The buildings. Records without a footprint do not affect the place.
    weather : epsm_core.Weather, path, int or None
        A weather file is used as it is. An ``int`` is a calendar year. ``None``
        takes the year from the energy declarations.

    Returns
    -------
    tuple of (epsm_core.Weather, str or None)
        The sentence is None when the user gave the weather file.
    """
    from epsm_core import Weather

    if isinstance(weather, Weather):
        return weather, None
    if weather is not None and not _is_year(weather):
        return Weather.from_epw(weather), None

    latitude, longitude = _centre(records)
    if weather is None:
        year, reason = _declared_year(records)
    else:
        year, reason = int(weather), "the year you gave"
    file = _weather_file(latitude, longitude, year)
    note = (
        f"Weather: {year}, {reason}; made by smhi2epw from SMHI data for the centre "
        "of the buildings"
    )
    if getattr(file, "status", "final") == "provisional":
        note += "; SMHI may still correct the data for this year"
    return Weather.from_epw(file.path), note


def _is_year(value):
    """Whether ``value`` is a whole number, also one from numpy or pandas."""
    return hasattr(value, "__index__") and not isinstance(value, bool)


def _centre(records):
    """Latitude and longitude of the middle of the buildings, to about 1 km."""
    from pyproj import Transformer

    points = []
    for record in records:
        geometry = getattr(record, "geometry", None)
        if geometry is None or geometry.is_empty:
            continue
        to_sweref = Transformer.from_crs(
            getattr(record, "crs", None) or "EPSG:3006", "EPSG:3006", always_xy=True
        )
        points.append(to_sweref.transform(geometry.centroid.x, geometry.centroid.y))
    if not points:
        raise ValueError(
            "No building has a footprint, so the weather's place is unknown; "
            + _OWN_FILE
        )
    x = sum(point[0] for point in points) / len(points)
    y = sum(point[1] for point in points) / len(points)
    farthest = max(((px - x) ** 2 + (py - y) ** 2) ** 0.5 for px, py in points) / 1000
    if farthest > MAX_DISTANCE_KM:
        raise ValueError(
            f"The buildings lie up to {farthest:.0f} km from their centre, too far "
            "apart for one weather file. Make one portfolio per place, or choose the "
            f"weather yourself: {_OWN_FILE}"
        )
    to_degrees = Transformer.from_crs("EPSG:3006", "EPSG:4326", always_xy=True)
    longitude, latitude = to_degrees.transform(x, y)
    return round(latitude, 2), round(longitude, 2)


def _declared_year(records):
    """The calendar year with most declared months, and why it was chosen."""
    from epsm_db.epc_heating import heating_target_from_record

    months = Counter()
    for record in records:
        if getattr(record, "selected_certificate", None) is None:
            continue
        target = heating_target_from_record(record)
        start, end = target.period_start, target.period_end_exclusive
        if start is None or end is None:
            continue
        first = start.year * 12 + start.month - 1
        last = end.year * 12 + end.month - 1
        if last - first != 12:
            continue
        months.update(month // 12 for month in range(first, last))
    if not months:
        raise ValueError(
            "No energy declaration here gives a twelve-month measurement period, so "
            f"the weather year is unknown. Choose it with weather=2022, or {_OWN_FILE}"
        )
    # The later year when two cover equally many months.
    year = max(months, key=lambda each: (months[each], each))
    return year, (
        f"the calendar year with most of the months measured in the energy "
        f"declarations ({months[year]} of {months.total()})"
    )


def _cache_folder():
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "epsm" / "weather"


def _weather_file(latitude, longitude, year):
    try:
        from smhi2epw import WeatherLibrary, get_weather
        from smhi2epw.batch import WeatherLocation
    except ImportError as error:
        raise ImportError(
            "Finding the weather needs smhi2epw: pip install smhi2epw. Without it, "
            + _OWN_FILE
        ) from error
    folder = _cache_folder()
    folder.mkdir(parents=True, exist_ok=True)
    return get_weather(
        WeatherLocation("buildings", latitude=latitude, longitude=longitude),
        year,
        library=WeatherLibrary(folder, create=True),
    )
