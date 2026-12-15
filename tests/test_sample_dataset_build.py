# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""The sample dataset build is checked offline with recorded-shape OSM and EPW inputs."""

import importlib.util
import json
import math
import re
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("pyproj")

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build_sample_dataset", ROOT / "scripts/build_sample_dataset.py"
)
build_sample = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_sample)

CONFIG = build_sample.load_config(ROOT / "datasets/sample/sample.toml")


def rectangle_response(query, *, tags_for_large=None):
    """Two closed ways in the queried bbox: one too small, one inside the area range."""
    south, west, north, east = map(
        float, re.search(r"\(([^)]*)\);out meta", query).group(1).split(",")
    )
    slot = next(
        s for s in CONFIG["buildings"] if s["bbox"] == [south, west, north, east]
    )
    lat0, lon0 = (south + north) / 2, (west + east) / 2
    side = math.sqrt(sum(slot["area_m2"]) / 2)
    dlat = side / 111_320
    dlon = side / (111_320 * math.cos(math.radians(lat0)))
    elements, node_id = [], 1000

    def way(way_id, scale, tags):
        nonlocal node_id
        corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
        refs = []
        for x, y in corners:
            node_id += 1
            elements.append(
                {
                    "type": "node",
                    "id": node_id,
                    "lat": lat0 + y * dlat * scale,
                    "lon": lon0 + x * dlon * scale,
                }
            )
            refs.append(node_id)
        elements.append(
            {
                "type": "way",
                "id": way_id,
                "version": 3,
                "timestamp": "2024-05-01T10:00:00Z",
                "nodes": refs + refs[:1],
                "tags": {"building": slot["building_tags"][0], **tags},
            }
        )

    way(5, 0.1, {})  # too small, lower id
    way(77, 1.0, tags_for_large or {})
    way(90, 1.0, {"building:levels": "2"})  # preferred: records levels
    return {"elements": elements}


def write_epw(weather, out_dir):
    year = weather["year"]
    header = [
        f"LOCATION,{weather['city']},,SWE,SMHI,{weather['station_id']},"
        f"{weather['latitude']},{weather['longitude']},1.0,10.0"
    ] + [f"H{i}" for i in range(7)]
    rows = []
    hours = 8784 if year % 4 == 0 else 8760
    for hour in range(hours):
        rows.append(",".join([str(year)] + ["0"] * 34))
    epw = Path(out_dir) / f"test_{year}.epw"
    epw.write_text("\n".join(header + rows) + "\n", encoding="utf-8")
    receipt = Path(f"{epw}.json")
    receipt.write_text(
        json.dumps(
            {
                "raw_responses": [
                    {
                        "url": "https://opendata-download-metobs.smhi.se/api/x",
                        "sha256": "0",
                    },
                    {
                        "url": "https://archive-api.open-meteo.com/v1/era5",
                        "sha256": "1",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    return epw, receipt


def fake_export(path):
    Path(path).write_text(
        json.dumps({"format": "epsm-data-catalogue-export"}), encoding="utf-8"
    )


@pytest.fixture
def built(tmp_path):
    archive = build_sample.build(
        CONFIG,
        tmp_path,
        fetch=rectangle_response,
        weather=write_epw,
        catalogue_export=fake_export,
        created="2026-12-14T00:00:00+00:00",
    )
    return archive, tmp_path / archive.stem


def test_build_writes_manifest_checksums_and_attribution(built):
    archive, root = built
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["format"] == "epsm-sample-dataset"
    paths = {entry["path"] for entry in manifest["files"]}
    assert {"buildings.geojson", "catalogue.json", "ATTRIBUTION.md"} <= paths
    sources = {s["id"]: s for s in manifest["sources"]}
    assert sources["openstreetmap"]["licence"] == "ODbL-1.0"
    assert sources["openstreetmap"]["files"] == ["buildings.geojson"]
    assert "open-meteo-era5" in sources  # receipt shows reanalysis recovery
    attribution = (root / "ATTRIBUTION.md").read_text(encoding="utf-8")
    assert "© OpenStreetMap contributors" in attribution and "ODbL" in attribution
    digest, name = Path(f"{archive}.sha256").read_text().split()
    assert name == archive.name and digest == build_sample.sha256(archive)
    with zipfile.ZipFile(archive) as bundle:
        assert f"{root.name}/manifest.json" in bundle.namelist()


def test_buildings_record_osm_identity_assumptions_and_archetype(built):
    _, root = built
    features = json.loads((root / "buildings.geojson").read_text())["features"]
    assert [f["id"] for f in features] == [s["id"] for s in CONFIG["buildings"]]
    for feature in features:
        props = feature["properties"]
        assert props["osm"]["id"] == 90 and props["osm"]["version"] == 3
        assert (
            props["storeys"] == 2 and props["storeys_source"] == "osm:building:levels"
        )
        assert props["construction_year_source"] == "assumed"
        assert re.fullmatch(r"(sf|mf)_se0\d", props["archetype_id"])
        assert props["weather"].startswith("weather/")
    assert features[0]["properties"]["archetype_id"] == "sf_se02"
    assert features[1]["properties"]["archetype_id"] == "mf_se01"


def test_osm_start_date_replaces_assumed_year():
    slot = CONFIG["buildings"][1]
    query = build_sample.overpass_query(slot, CONFIG["osm_date"])
    data = rectangle_response(query, tags_for_large={"start_date": "1972"})
    data["elements"] = [e for e in data["elements"] if e.get("id") != 90]
    way, footprint = build_sample.select_way(data, slot)
    from epsm_data import Catalogue

    feature = build_sample.building_feature(
        slot, way, data, footprint, Catalogue.load(), "weather/x.epw"
    )
    assert feature["properties"]["construction_year"] == 1972
    assert feature["properties"]["archetype_id"] == "mf_se02"


def test_check_detects_tampering(built):
    _, root = built
    (root / "buildings.geojson").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        build_sample.check(root)


def test_no_matching_way_names_the_slot():
    slot = CONFIG["buildings"][0]
    with pytest.raises(ValueError, match=slot["id"]):
        build_sample.select_way({"elements": []}, slot)


def test_query_is_pinned_to_the_osm_date():
    query = build_sample.overpass_query(CONFIG["buildings"][0], CONFIG["osm_date"])
    assert f'[date:"{CONFIG["osm_date"]}"]' in query and "out meta" in query
