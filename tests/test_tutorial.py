# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""docs/tutorial.md runs as written on the sample dataset.

Set ``EPSM_SAMPLE`` to the published sample zip to run it on the real data;
otherwise it runs on the offline stand-in that ``test_sample`` builds.
"""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("pyproj")
pytest.importorskip("epsm_rc")
pytest.importorskip("matplotlib")
pytest.importorskip("openpyxl")

PAGE = Path(__file__).resolve().parents[1] / "docs" / "tutorial.md"
BLOCK = re.compile(r"(<!-- not run[^>]*-->\n)?```python\n(.*?)```", re.S)


def blocks():
    """The page's Python blocks that run, in order."""
    return [
        code
        for skip, code in BLOCK.findall(PAGE.read_text(encoding="utf-8"))
        if not skip
    ]


@pytest.fixture
def sample_path(tmp_path_factory, monkeypatch):
    real = os.environ.get("EPSM_SAMPLE")
    if real:
        return real
    import test_sample
    import test_sample_dataset_build as helpers

    archive = helpers.build_sample.build(
        helpers.CONFIG,
        tmp_path_factory.mktemp("sample"),
        fetch=helpers.rectangle_response,
        weather=test_sample._weather,
        catalogue_export=helpers.fake_export,
        created="2026-12-14T00:00:00+00:00",
    )
    monkeypatch.setenv("EPSM_SAMPLE", str(archive))
    return archive


def test_tutorial_runs_on_the_sample(sample_path, tmp_path, monkeypatch):
    import matplotlib

    matplotlib.use("Agg")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "outputs" / "tutorial").mkdir(parents=True)
    code = blocks()
    assert len(code) >= 12
    namespace = {"__name__": "tutorial"}
    for block in code:
        exec(compile(block, str(PAGE), "exec"), namespace)

    results = namespace["results"]
    assert namespace["report"].ready
    frame = namespace["frame"]
    assert set(frame["package"]) == {
        "Baseline",
        "New windows",
        "Envelope",
        "Envelope, then heat pump",
    }
    staged = frame[frame["package"] == "Envelope, then heat pump"]
    assert list(staged["year"].drop_duplicates()) == [2027, 2035]
    assert (frame["status"] == "complete").all(), results.table("trust")
    assert (tmp_path / "outputs" / "tutorial" / "results.xlsx").is_file()
    assert (tmp_path / "outputs" / "tutorial" / "cost.png").is_file()


@pytest.mark.parametrize("name", ["tutorial.md", "validation.md"])
def test_page_links_resolve(name):
    page = PAGE.parent / name
    text = page.read_text(encoding="utf-8")
    for target in re.findall(r"\]\(((?!https?:)[^)#]+)", text):
        assert (page.parent / target).exists(), target
