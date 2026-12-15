# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""epsm.sample() on a stand-in dataset built without network."""

import json
import shutil
import sys
from importlib.resources import files
from pathlib import Path

import pytest

pytest.importorskip("pyproj")
pytest.importorskip("epsm_rc")

import test_sample_dataset_build as helpers

import epsm

module = sys.modules["epsm.sample"]


def _weather(weather, out_dir):
    """Write RC's bundled Gothenburg weather as one calendar year."""
    lines = (
        (files("epsm_rc") / "data/epw/goteborg.epw")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    rows = [
        ",".join([str(weather["year"]), *line.split(",")[1:]]) for line in lines[8:]
    ]
    epw = Path(out_dir) / "goteborg.epw"
    epw.write_text("\n".join(lines[:8] + rows) + "\n", encoding="utf-8")
    receipt = Path(f"{epw}.json")
    receipt.write_text(json.dumps({"raw_responses": []}), encoding="utf-8")
    return epw, receipt


@pytest.fixture(scope="module")
def archive(tmp_path_factory):
    return helpers.build_sample.build(
        helpers.CONFIG,
        tmp_path_factory.mktemp("sample"),
        fetch=helpers.rectangle_response,
        weather=_weather,
        catalogue_export=helpers.fake_export,
        created="2026-12-14T00:00:00+00:00",
    )


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv(module.ENVIRONMENT_VARIABLE, raising=False)
    return tmp_path / "cache" / "epsm" / "sample"


def test_sample_loads_ready_buildings_with_their_assumptions(archive, cache):
    loaded = epsm.sample(archive)
    assert [b.identifier for b in loaded.buildings] == [
        "single-family-1970s",
        "multi-family-1950s",
        "multi-family-1970",
    ]
    assert loaded.path == cache / archive.stem
    assert "OpenStreetMap" in loaded.attribution and "next: epsm.Portfolio" in repr(
        loaded
    )
    portfolio = epsm.Portfolio(loaded.buildings, weather=loaded.weather)
    assert portfolio.check().ready
    notes = portfolio.assumptions["multi-family-1950s"]
    assert any("Footprint from OpenStreetMap" in note for note in notes)
    assert any("district heat" in note for note in notes)


def test_sample_reads_a_folder_the_environment_and_then_the_cache(
    archive, cache, monkeypatch
):
    folder = archive.with_suffix("")
    assert epsm.sample(folder).path == folder
    monkeypatch.setenv(module.ENVIRONMENT_VARIABLE, str(archive))
    assert epsm.sample().path == cache / archive.stem
    monkeypatch.delenv(module.ENVIRONMENT_VARIABLE)
    assert epsm.sample().path == cache / module.SAMPLE_NAME  # cached copy, no network


def test_sample_without_a_copy_says_how_to_get_one(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "SAMPLE_SHA256", None)
    monkeypatch.setattr(module, "_bundled", lambda: tmp_path / "absent.zip")
    with pytest.raises(FileNotFoundError, match="epsm.sample\\(path="):
        epsm.sample()
    with pytest.raises(FileNotFoundError, match="No sample dataset"):
        epsm.sample(tmp_path / "nowhere.zip")


def test_sample_refuses_a_changed_file_and_a_foreign_zip(archive, tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(archive.with_suffix(""), folder)
    with (folder / "buildings.geojson").open("a", encoding="utf-8") as stream:
        stream.write(" ")
    with pytest.raises(ValueError, match="checksum mismatch for buildings.geojson"):
        epsm.sample(folder)
    import zipfile

    foreign = tmp_path / "foreign.zip"
    with zipfile.ZipFile(foreign, "w") as bundle:
        bundle.writestr("../outside.txt", "x")
    with pytest.raises(ValueError, match="not a sample dataset zip"):
        epsm.sample(foreign)
    assert not (tmp_path / "outside.txt").exists()


def test_sample_heating_choice_is_applied_and_recorded(archive):
    loaded = epsm.sample(archive, heating="electric_direct")
    assert any("electric" in note.lower() for note in loaded.buildings[0].assumptions)


def test_sample_downloads_once_and_refuses_another_file(
    archive, cache, monkeypatch, tmp_path
):
    monkeypatch.setattr(module, "_bundled", lambda: tmp_path / "absent.zip")
    monkeypatch.setattr(module, "SAMPLE_URL", archive.as_uri())
    monkeypatch.setattr(module, "SAMPLE_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="checksum does not match"):
        epsm.sample()
    assert not (cache / module.SAMPLE_NAME).exists()
    monkeypatch.setattr(module, "SAMPLE_SHA256", module._sha256(archive))
    assert epsm.sample().path == cache / module.SAMPLE_NAME
    monkeypatch.setattr(module, "SAMPLE_URL", (tmp_path / "gone.zip").as_uri())
    assert (
        epsm.sample().path == cache / module.SAMPLE_NAME
    )  # cached, no second download


def test_sample_that_cannot_be_downloaded_says_how_to_get_one(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "_bundled", lambda: tmp_path / "absent.zip")
    monkeypatch.setattr(module, "SAMPLE_URL", (tmp_path / "gone.zip").as_uri())
    with pytest.raises(FileNotFoundError, match="epsm.sample\\(path="):
        epsm.sample()


def test_the_pinned_checksum_is_a_sha256():
    assert len(module.SAMPLE_SHA256) == 64 and int(module.SAMPLE_SHA256, 16) >= 0
