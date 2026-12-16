# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""Check the pieces of the combined documentation site that need no build."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "build_docs_site", ROOT / "scripts" / "build_docs_site.py"
)
site = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = site  # dataclasses look the module up while loading
SPEC.loader.exec_module(site)


def test_every_pinned_package_has_one_site_path():
    pins = json.loads((ROOT / "compatibility.json").read_text())["packages"]
    names = [package.name for package in site.PACKAGES]
    paths = [package.path for package in site.PACKAGES]
    assert sorted(names) == sorted(pins)
    assert len(set(paths)) == len(paths)


def test_platform_name_comes_from_the_manifest():
    assert site.platform_name({"platform": {"name": "EPSM 2026.12"}}) == "EPSM 2026.12"
    assert site.platform_name({"platform": "EPSM 2026.12"}) == "EPSM 2026.12"
    assert site.platform_name({}) == "EPSM"


def test_site_bar_links_each_page_back_to_the_landing_page(tmp_path):
    page = tmp_path / "core" / "api" / "building.html"
    page.parent.mkdir(parents=True)
    page.write_text('<html><body class="x"><h1>Building</h1></body></html>')
    site.add_site_bar(tmp_path / "core", "EPSM 2026.12", "EPSM Core", "0.12.0")
    text = page.read_text()
    assert '<body class="x"><div' in text
    assert 'href="../../index.html"' in text
    assert "EPSM Core 0.12.0" in text


def test_landing_page_lists_each_package_with_its_reference():
    row = {
        "name": "epsm_core",
        "title": "EPSM Core",
        "path": "core",
        "version": "0.12.0",
        "description": "Physical building model",
        "guide": "https://example.org/guide.md",
        "guide_label": "Guide",
        "source": "https://example.org/source",
    }
    page = site.landing_page("EPSM 2026.12", [row])
    assert "<title>EPSM 2026.12 documentation</title>" in page
    assert 'href="core/index.html"' in page
    assert "0.12.0" in page
