# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""Build the public EPSM sample dataset from pinned, openly licensed sources.

The dataset holds a few OpenStreetMap building footprints with epsm_data
archetype assignments, one SMHI-derived EPW compiled by smhi2epw, and an
epsm_data catalogue export. It needs no PostGIS and no licensed data.

Building needs network access to the Overpass API, SMHI open data and, when
smhi2epw recovers gaps, Open-Meteo. Checking a built dataset is offline::

    python scripts/build_sample_dataset.py datasets/sample/sample.toml --out dist/sample
    python scripts/build_sample_dataset.py --check dist/sample/epsm-sample-gothenburg-2026.12

See docs/sample-dataset.md for the format, sources and licences.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
import zipfile
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

FORMAT = "epsm-sample-dataset"
FORMAT_VERSION = 1
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
TARGET_CRS = "EPSG:3006"
ZIP_TIME = (2026, 1, 1, 0, 0, 0)
BUILDING_TAG_KEYS = (
    "building",
    "building:levels",
    "building:min_level",
    "roof:levels",
    "height",
    "building:height",
    "start_date",
    "building:use",
)
REQUIRED_BUILDING_KEYS = (
    "id",
    "name",
    "category",
    "bbox",
    "building_tags",
    "area_m2",
    "assumed_construction_year",
    "assumed_storeys",
    "storey_height_m",
)

ODBL = {
    "id": "openstreetmap",
    "name": "OpenStreetMap",
    "licence": "ODbL-1.0",
    "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
    "attribution": "© OpenStreetMap contributors",
    "url": "https://www.openstreetmap.org/copyright",
    "files": ["buildings.geojson"],
}
SMHI = {
    "id": "smhi",
    "name": "SMHI open data (MetObs and STRÅNG)",
    "licence": "CC-BY-4.0",
    "licence_url": "https://creativecommons.org/licenses/by/4.0/",
    "attribution": "Swedish Meteorological and Hydrological Institute (SMHI), "
    "processed with smhi2epw",
    "url": "https://www.smhi.se/data/oppna-data/information-om-oppna-data/villkor-for-anvandning",
    "files": [],
}
OPEN_METEO = {
    "id": "open-meteo-era5",
    "name": "Copernicus ERA5 reanalysis via Open-Meteo",
    "licence": "CC-BY-4.0",
    "licence_url": "https://creativecommons.org/licenses/by/4.0/",
    "attribution": "Weather data by Open-Meteo.com; contains modified Copernicus "
    "Climate Change Service information",
    "url": "https://open-meteo.com/en/license",
    "files": [],
}
EPSM_DATA = {
    "id": "epsm-data",
    "name": "EPSM Data catalogue export",
    "licence": "MIT",
    "licence_url": "https://github.com/SB-Chalmers/epsm_data/blob/main/LICENSE",
    "attribution": "EPSM Data contributors; upstream sources are listed in the export",
    "url": "https://github.com/SB-Chalmers/epsm_data",
    "files": ["catalogue.json"],
}


def load_config(path):
    """Read and validate the pinned TOML configuration."""
    config = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("dataset_id", "version", "title", "osm_date", "weather", "buildings"):
        if key not in config:
            raise ValueError(f"{path}: missing {key!r}")
    datetime.fromisoformat(config["osm_date"].replace("Z", "+00:00"))
    ids = set()
    for spec in config["buildings"]:
        missing = [key for key in REQUIRED_BUILDING_KEYS if key not in spec]
        if missing:
            raise ValueError(f"{path}: building {spec.get('id')!r} misses {missing}")
        if spec["id"] in ids:
            raise ValueError(f"{path}: duplicate building id {spec['id']!r}")
        ids.add(spec["id"])
        south, west, north, east = spec["bbox"]
        if not (south < north and west < east):
            raise ValueError(
                f"{path}: building {spec['id']!r} bbox must be [S, W, N, E]"
            )
    for key in ("station_id", "year", "city", "latitude", "longitude"):
        if key not in config["weather"]:
            raise ValueError(f"{path}: weather misses {key!r}")
    return config


def overpass_query(spec, osm_date):
    """Return the Overpass QL query for one building slot, as of ``osm_date``."""
    tags = "|".join(re.escape(tag) for tag in spec["building_tags"])
    south, west, north, east = spec["bbox"]
    return (
        f'[out:json][timeout:60][date:"{osm_date}"];'
        f'way["building"~"^({tags})$"]({south},{west},{north},{east});'
        "out meta;>;out skel qt;"
    )


def fetch_overpass(query, url=OVERPASS_URL, timeout_s=90.0):
    """POST one query to the Overpass API and return the decoded JSON."""
    request = Request(
        url,
        data=urlencode({"data": query}).encode(),
        headers={"User-Agent": "epsm-sample-dataset-build"},
    )
    with urlopen(request, timeout=timeout_s) as response:
        return json.load(response)


def select_way(data, spec):
    """Pick the slot's way deterministically and return it with its metric footprint."""
    from epsm_core.gis import footprint_from_overpass

    low, high = spec["area_m2"]
    candidates = []
    for way in data.get("elements", []):
        if way.get("type") != "way":
            continue
        try:
            footprint = footprint_from_overpass(
                data, way_id=way["id"], target_crs=TARGET_CRS
            )
        except ValueError:
            continue
        if low <= footprint.area_m2 <= high:
            has_levels = "building:levels" in (way.get("tags") or {})
            candidates.append(((not has_levels, way["id"]), way, footprint))
    if not candidates:
        raise ValueError(
            f"No OSM way in {spec['bbox']} matches building {spec['id']!r} "
            f"(tags {spec['building_tags']}, area {spec['area_m2']} m²); "
            "adjust bbox or area_m2 in the configuration"
        )
    _, way, footprint = min(candidates, key=lambda item: item[0])
    return way, footprint


def _year(value):
    match = re.match(r"^\s*~?(\d{4})", str(value or ""))
    return int(match.group(1)) if match else None


def _levels(value):
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() and number > 0 else None


def building_feature(spec, way, data, footprint, catalogue, weather_path):
    """Return one RFC 7946 GeoJSON Feature with its archetype and evidence."""
    nodes = {
        e["id"]: (e["lon"], e["lat"])
        for e in data["elements"]
        if e.get("type") == "node"
    }
    ring = [list(nodes[n]) for n in way["nodes"]]
    tags = way.get("tags") or {}
    year = _year(tags.get("start_date"))
    year_source = "osm:start_date" if year else "assumed"
    year = year or spec["assumed_construction_year"]
    storeys = _levels(tags.get("building:levels"))
    storeys_source = "osm:building:levels" if storeys else "assumed"
    storeys = storeys or spec["assumed_storeys"]
    archetype = catalogue.for_year(spec["category"], year)
    properties = {
        "building_id": spec["id"],
        "name": spec["name"],
        "category": spec["category"],
        "construction_year": year,
        "construction_year_source": year_source,
        "storeys": storeys,
        "storeys_source": storeys_source,
        "storey_height_m": spec["storey_height_m"],
        "storey_height_source": "assumed",
        "footprint_area_m2": round(footprint.area_m2, 2),
        "footprint_area_crs": TARGET_CRS,
        "archetype_id": archetype.archetype_id,
        "archetype_state": "existing",
        "weather": weather_path,
        "osm": {
            "type": "way",
            "id": way["id"],
            "version": way.get("version"),
            "timestamp": way.get("timestamp"),
            "url": f"https://www.openstreetmap.org/way/{way['id']}",
        },
        "osm_tags": {key: tags[key] for key in BUILDING_TAG_KEYS if key in tags},
        "attribution": ODBL["attribution"],
    }
    return {
        "type": "Feature",
        "id": spec["id"],
        "geometry": {"type": "Polygon", "coordinates": [ring]},
        "properties": properties,
    }


def compile_weather(weather, out_dir):
    """Compile the pinned SMHI year with smhi2epw and return (epw, receipt) paths."""
    from smhi2epw import EPWConfig, compile_epw

    name = f"{weather['city'].lower()}_{weather['station_id']}_{weather['year']}.epw"
    out = Path(out_dir) / name
    compile_epw(
        EPWConfig(
            year=weather["year"],
            output_path=str(out),
            station_id=weather["station_id"],
            city=weather["city"],
            country="SWE",
            utc_offset=1.0,
            latitude=weather["latitude"],
            longitude=weather["longitude"],
        )
    )
    return out, Path(f"{out}.json")


def export_catalogue(path):
    """Write the epsm_data catalogue export through its public command."""
    from epsm_data.cli import main

    revision = _package_revision("epsm_data")
    if main(["--export", str(path), "--revision", revision]) != 0:
        raise RuntimeError("epsm-catalogue --export failed")


def _package_revision(name):
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return "not installed"
    direct = dist.read_text("direct_url.json")
    commit = json.loads(direct).get("vcs_info", {}).get("commit_id") if direct else None
    return f"{dist.version}+{commit[:12]}" if commit else dist.version


def _receipt_hosts(receipt_path):
    try:
        receipt = json.loads(Path(receipt_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {
        urlparse(r.get("url", "")).hostname or ""
        for r in receipt.get("raw_responses", [])
    }


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def attribution_text(config, sources):
    lines = [
        f"# {config['title']}",
        "",
        f"Dataset `{config['dataset_id']}` version {config['version']}. Each file keeps the",
        "licence of the source it comes from:",
        "",
    ]
    for source in sources:
        files = ", ".join(f"`{name}`" for name in source["files"]) or "(none)"
        lines += [
            f"## {source['name']}",
            "",
            f"- Files: {files}",
            f"- Licence: {source['licence']} ({source['licence_url']})",
            f"- Attribution: {source['attribution']}",
            f"- Terms: {source['url']}",
            "",
        ]
    lines += [
        "## Notes",
        "",
        "`buildings.geojson` is a derivative database of OpenStreetMap and is",
        "distributed under the Open Database License 1.0. Footprints are unchanged",
        "OSM geometry; storeys, construction years and archetype IDs are EPSM",
        "assumptions recorded per building under `*_source`.",
        "",
        "The EPW is processed SMHI observation data: smhi2epw fills gaps, derives",
        "solar components and converts units. Its receipt lists every source response.",
        "",
        "`manifest.json` lists every file with its SHA-256 checksum.",
        "",
    ]
    return "\n".join(lines)


def build(
    config,
    out_root,
    *,
    fetch=fetch_overpass,
    weather=compile_weather,
    catalogue_export=export_catalogue,
    created=None,
):
    """Build the dataset directory and its zip; return the zip path."""
    from epsm_data import Catalogue

    name = f"{config['dataset_id']}-{config['version']}"
    root = Path(out_root) / name
    if root.exists():
        raise FileExistsError(f"{root} exists; remove it to rebuild")
    (root / "weather").mkdir(parents=True)
    epw, receipt = weather(config["weather"], root / "weather")
    epw_rel = epw.relative_to(root).as_posix()

    catalogue = Catalogue.load()
    features = []
    for spec in config["buildings"]:
        data = fetch(overpass_query(spec, config["osm_date"]))
        way, footprint = select_way(data, spec)
        features.append(
            building_feature(spec, way, data, footprint, catalogue, epw_rel)
        )
    collection = {
        "type": "FeatureCollection",
        "name": config["dataset_id"],
        "attribution": ODBL["attribution"],
        "license": ODBL["licence"],
        "features": features,
    }
    (root / "buildings.geojson").write_text(
        json.dumps(collection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    catalogue_export(root / "catalogue.json")

    weather_files = [epw_rel] + (
        [receipt.relative_to(root).as_posix()] if receipt.exists() else []
    )
    sources = [ODBL, {**SMHI, "files": weather_files}]
    if any("open-meteo" in host for host in _receipt_hosts(receipt)):
        sources.append({**OPEN_METEO, "files": weather_files})
    sources.append(EPSM_DATA)
    (root / "ATTRIBUTION.md").write_text(
        attribution_text(config, sources), encoding="utf-8"
    )

    files = sorted(p for p in root.rglob("*") if p.is_file())
    manifest = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "dataset_id": config["dataset_id"],
        "version": config["version"],
        "title": config["title"],
        "created": created
        or datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "osm_date": config["osm_date"],
        "buildings": "buildings.geojson",
        "weather": [
            {
                "path": epw_rel,
                "station_id": config["weather"]["station_id"],
                "year": config["weather"]["year"],
            }
        ],
        "catalogue": "catalogue.json",
        "sources": sources,
        "tools": {
            pkg: _package_revision(pkg)
            for pkg in ("epsm", "epsm_core", "epsm_data", "smhi2epw")
        },
        "files": [
            {
                "path": p.relative_to(root).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256(p),
            }
            for p in files
        ],
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    check(root)
    archive = Path(out_root) / f"{name}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(
                f"{name}/{path.relative_to(root).as_posix()}", ZIP_TIME
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            bundle.writestr(info, path.read_bytes())
    Path(f"{archive}.sha256").write_text(
        f"{sha256(archive)}  {archive.name}\n", encoding="utf-8"
    )
    return archive


def check(root):
    """Verify checksums and that every building loads offline; return a summary."""
    from epsm_core.gis import footprints_from_geojson
    from epsm_data import Catalogue

    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if (manifest.get("format"), manifest.get("format_version")) != (
        FORMAT,
        FORMAT_VERSION,
    ):
        raise ValueError(f"{root}: not an {FORMAT} v{FORMAT_VERSION} manifest")
    listed = {entry["path"] for entry in manifest["files"]}
    present = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    extra = present - listed - {"manifest.json"}
    if extra or listed - present:
        raise ValueError(
            f"{root}: unlisted {sorted(extra)}, missing {sorted(listed - present)}"
        )
    for entry in manifest["files"]:
        if sha256(root / entry["path"]) != entry["sha256"]:
            raise ValueError(f"{root}: checksum mismatch for {entry['path']}")
    licensed = {name for source in manifest["sources"] for name in source["files"]}
    if listed - licensed - {"ATTRIBUTION.md"}:
        raise ValueError(
            f"{root}: no source or licence for {sorted(listed - licensed)}"
        )

    catalogue = Catalogue.load()
    footprints = footprints_from_geojson(
        root / manifest["buildings"], target_crs=TARGET_CRS
    )
    summary = []
    for footprint in footprints:
        props = footprint.properties
        geometry = footprint.geometry(
            storeys=props["storeys"], storey_height_m=props["storey_height_m"]
        )
        catalogue.get(props["archetype_id"], state=props["archetype_state"])
        if not (root / props["weather"]).is_file():
            raise ValueError(f"{root}: {props['building_id']} weather file is missing")
        summary.append(
            {
                "building_id": props["building_id"],
                "archetype_id": props["archetype_id"],
                "conditioned_floor_area_m2": round(
                    geometry.conditioned_floor_area_m2, 1
                ),
            }
        )
    for item in manifest["weather"]:
        _check_epw(root / item["path"], item["year"])
    return summary


def _check_epw(path, year):
    """Check EPW shape without smhi2epw: 8 headers, a full year of 35-field rows."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].startswith("LOCATION,"):
        raise ValueError(f"{path}: not an EPW file")
    rows = [line.split(",") for line in lines[8:] if line.strip()]
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    if len(rows) != (8784 if leap else 8760) or any(len(row) != 35 for row in rows):
        raise ValueError(f"{path}: expected a full {year} of 35-field hourly rows")
    if {row[0] for row in rows} != {str(year)}:
        raise ValueError(f"{path}: rows are not all from {year}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("config", nargs="?", help="Pinned TOML configuration to build")
    parser.add_argument(
        "--out", default="dist/sample", help="Output folder (default dist/sample)"
    )
    parser.add_argument(
        "--check", metavar="DIR", help="Verify a built dataset folder offline"
    )
    args = parser.parse_args(argv)
    if bool(args.config) == bool(args.check):
        parser.error("give a configuration to build, or --check DIR")
    if args.check:
        print(json.dumps(check(args.check), indent=2))
        return 0
    archive = build(load_config(args.config), args.out)
    print(f"Built {archive} (sha256 in {archive.name}.sha256)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
