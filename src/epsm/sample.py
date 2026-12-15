"""The public sample dataset: a few open buildings and a weather file, ready to use.

``epsm.sample()`` loads the dataset described in ``docs/sample-dataset.md``:
OpenStreetMap footprints with Data archetypes and one year of SMHI weather. It
needs no database and, once the dataset is on this machine, no network.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from urllib.request import urlopen

__all__ = ["Sample", "sample", "SAMPLE_NAME"]

FORMAT = "epsm-sample-dataset"
SAMPLE_NAME = "epsm-sample-gothenburg-2026.12"
#: Where the published zip is fetched from when no local copy is found, and the
#: SHA-256 of the 2026.12 build. A download that does not match is refused.
SAMPLE_URL = (
    "https://github.com/SB-Chalmers/epsm/releases/download/"
    f"sample-2026.12/{SAMPLE_NAME}.zip"
)
SAMPLE_SHA256 = "e1b72174578e10ec07237cced4f4a0de255b89f6f5059451fd01bf627e5703f3"
ENVIRONMENT_VARIABLE = "EPSM_SAMPLE"


@dataclass(frozen=True)
class Sample:
    """A loaded sample dataset.

    Attributes
    ----------
    buildings : tuple of epsm.Building
        Simulation-ready buildings. Each one lists what was assumed in
        ``building.assumptions``.
    weather : epsm_core.Weather
        The dataset's annual weather file.
    path : pathlib.Path
        Folder the dataset was read from.
    manifest : dict
        The dataset's ``manifest.json``: sources, licences and checksums.
    """

    buildings: tuple
    weather: object
    path: Path
    manifest: dict = field(repr=False)

    @property
    def attribution(self):
        """Licence and attribution text to keep with anything you share."""
        return (self.path / "ATTRIBUTION.md").read_text(encoding="utf-8")

    def __repr__(self):
        return (
            f"Sample({self.manifest['dataset_id']} {self.manifest['version']}: "
            f"{len(self.buildings)} buildings, weather {self.weather.climate.calendar_year}; "
            "next: epsm.Portfolio(sample.buildings, weather=sample.weather))"
        )


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _cache_folder():
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "epsm" / "sample"


def _unpack(archive, destination):
    """Extract a dataset zip beside ``destination`` and move it into place."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        roots = {name.split("/", 1)[0] for name in names}
        if len(roots) != 1 or any(
            name.startswith(("/", "\\")) or ".." in Path(name).parts for name in names
        ):
            raise ValueError(f"{archive}: not a sample dataset zip")
        staging = Path(tempfile.mkdtemp(dir=destination.parent, prefix=".unpack-"))
        try:
            bundle.extractall(staging)
            if destination.exists():
                shutil.rmtree(destination)
            (staging / roots.pop()).rename(destination)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
    return destination


def _download(destination):
    if SAMPLE_SHA256 is None:
        return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=destination.parent, suffix=".zip")
    os.close(handle)
    try:
        try:
            with (
                urlopen(SAMPLE_URL, timeout=60) as response,
                open(name, "wb") as stream,
            ):  # noqa: S310
                shutil.copyfileobj(response, stream)
        except OSError:
            # Offline, or the release is not reachable: the caller explains what to do.
            return None
        if _sha256(name) != SAMPLE_SHA256:
            raise ValueError(
                f"{SAMPLE_URL}: checksum does not match the pinned SHA-256"
            )
        return _unpack(name, destination)
    finally:
        Path(name).unlink(missing_ok=True)


def _bundled():
    return files("epsm").joinpath("data", f"{SAMPLE_NAME}.zip")


def _locate(path):
    """Return the dataset folder from an explicit path, this machine or the release."""
    chosen = path or os.environ.get(ENVIRONMENT_VARIABLE)
    cached = _cache_folder() / SAMPLE_NAME
    if chosen:
        chosen = Path(chosen).expanduser().resolve()
        if chosen.is_dir():
            return chosen
        if chosen.is_file() and chosen.suffix == ".zip":
            return _unpack(chosen, _cache_folder() / chosen.stem)
        raise FileNotFoundError(f"No sample dataset folder or zip at {chosen}")
    if (cached / "manifest.json").is_file():
        return cached
    bundled = _bundled()
    if bundled.is_file():
        return _unpack(bundled, cached)
    downloaded = _download(cached)
    if downloaded is not None:
        return downloaded
    raise FileNotFoundError(
        "The sample dataset is not on this machine. Download "
        f"{SAMPLE_NAME}.zip from the EPSM releases and call epsm.sample(path=...), "
        f"or set {ENVIRONMENT_VARIABLE} to it. To build it yourself, see "
        "docs/sample-dataset.md."
    )


def sample(path=None, *, heating="district_heat"):
    """Load the sample dataset as ready-to-use buildings and weather.

    Parameters
    ----------
    path : str or pathlib.Path, optional
        A dataset folder or its zip. Without it, the ``EPSM_SAMPLE`` environment
        variable, then the copy cached on this machine, then the published
        release are tried, in that order.
    heating : {'district_heat', 'electric_direct', 'fuel', 'heat_pump'}, optional
        Space-heating supply assumed for every building; the dataset does not
        record one. District heat by default.

    Returns
    -------
    Sample
        ``sample.buildings`` and ``sample.weather``, for
        ``epsm.Portfolio(sample.buildings, weather=sample.weather)``.

    Raises
    ------
    FileNotFoundError
        No copy of the dataset was found and none could be downloaded.
    ValueError
        A file does not match the checksum in the dataset's manifest.
    ImportError
        ``epsm_core[gis]`` is not installed; it reads the footprints.

    Notes
    -----
    A zip is unpacked once into the user cache folder (``~/.cache/epsm/sample``
    or ``$XDG_CACHE_HOME``). Every file is checked against the manifest before
    use. The buildings are OpenStreetMap footprints extruded by their storey
    count, completed with the Data archetype for their type and year and with
    the assumptions listed on each building. They are examples for learning the
    workflow, not validated models of the real buildings. Footprints are
    © OpenStreetMap contributors under ODbL 1.0; see ``sample.attribution``.

    Examples
    --------
    >>> import epsm
    >>> sample = epsm.sample()                            # doctest: +SKIP
    >>> [building.identifier for building in sample.buildings]  # doctest: +SKIP
    ['single-family-1970s', 'multi-family-1950s', 'multi-family-1970']
    """
    from epsm_core import Weather

    from .portfolio import building_from_archetype

    root = _locate(path)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("format") != FORMAT or manifest.get("format_version") != 1:
        raise ValueError(f"{root}: not an {FORMAT} version 1 dataset")
    for entry in manifest["files"]:
        if _sha256(root / entry["path"]) != entry["sha256"]:
            raise ValueError(f"{root}: checksum mismatch for {entry['path']}")
    try:
        from epsm_core.gis import footprints_from_geojson

        footprints = footprints_from_geojson(
            root / manifest["buildings"], target_crs="EPSG:3006"
        )
    except ImportError as error:
        raise ImportError(
            "epsm.sample() reads footprints with epsm_core's GIS reader: "
            "pip install 'epsm[examples]' or 'epsm_core[gis]'"
        ) from error
    weather = Weather.from_epw(root / manifest["weather"][0]["path"])
    buildings = []
    for footprint in footprints:
        properties = footprint.properties
        notes = [
            f"Footprint from OpenStreetMap ({properties['osm']['url']}), extruded by "
            f"{properties['storeys']} storeys ({properties['storeys_source']}) of "
            f"{properties['storey_height_m']:g} m ({properties['storey_height_source']})",
            f"Construction year {properties['construction_year']} "
            f"({properties['construction_year_source']})",
        ]
        building, more = building_from_archetype(
            footprint.polygon,
            category=properties["category"],
            construction_year=properties["construction_year"],
            storeys=properties["storeys"],
            storey_height_m=properties["storey_height_m"],
            identifier=properties["building_id"],
            heating=heating,
            calendar_year=weather.climate.calendar_year,
            source_crs=footprint.crs,
        )
        building._assumptions = (*notes, *more)
        buildings.append(building)
    return Sample(tuple(buildings), weather, root, manifest)
