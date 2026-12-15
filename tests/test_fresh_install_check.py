# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""The fresh-install check refuses gaps and runs the archetype journey."""

import importlib.util
import json
from importlib import metadata
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_fresh_install.py"


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("check_fresh_install", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_missing_package_is_named(check, monkeypatch):
    real = metadata.version

    def version(name):
        if name == "epsm_studies":
            raise metadata.PackageNotFoundError(name)
        return real(name)

    monkeypatch.setattr(check.metadata, "version", version)
    with pytest.raises(SystemExit, match="epsm_studies is not installed"):
        check.installed_versions(allow_checkout=True)


def test_the_archetype_journey_writes_a_receipt(check, tmp_path):
    for name in check.PACKAGES:
        pytest.importorskip(name)
    check.main(["--directory", str(tmp_path), "--allow-checkout"])
    receipt = json.loads((tmp_path / "fresh-install-receipt.json").read_text())
    assert set(receipt["versions"]) == set(check.PACKAGES)
    rows = receipt["archetype_rows"]
    assert [(row["building"], row["package"]) for row in rows] == [
        ("house", "Baseline"),
        ("house", "Envelope"),
        ("block", "Baseline"),
        ("block", "Envelope"),
    ]
    assert (tmp_path / "archetypes/archetype-results.csv").is_file()
