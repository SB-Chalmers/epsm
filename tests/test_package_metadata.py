"""Package metadata a release relies on, read without importing epsm."""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _project():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]


def test_version_is_static():
    project = _project()
    assert "version" not in project.get("dynamic", [])
    assert project["version"]


def test_metadata_has_what_an_index_page_needs():
    project = _project()
    assert project["readme"] == "README.md"
    assert project["license"] == "MIT"
    assert {"Repository", "Issues"} <= set(project["urls"])
