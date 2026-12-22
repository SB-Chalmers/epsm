# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""Check display-gate evidence and prerequisite failures without running engines."""

import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_viewer_scene.py"


@pytest.fixture
def handover():
    spec = importlib.util.spec_from_file_location("viewer_handover", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def combination(tmp_path):
    path = tmp_path / "compatibility.json"
    path.write_text(
        json.dumps(
            {
                "packages": {
                    "epsm_core": {"version": "0.8.0", "revision": "a" * 40},
                    "epsm_viewer": {
                        "version": "0.1.0",
                        "revision": "b" * 40,
                        "role": "display",
                    },
                }
            }
        )
    )
    return path


def test_requires_captured_source_revisions_matching_the_manifest(
    handover, combination
):
    selected = handover.read_combination(combination, "a" * 40, "b" * 40)
    assert selected["epsm_core"]["version"] == "0.8.0"
    assert selected["epsm_viewer"]["revision"] == "b" * 40
    with pytest.raises(RuntimeError, match="checkout.*manifest"):
        handover.read_combination(combination, "c" * 40, "b" * 40)


def test_main_accepts_new_immutable_source_revisions(handover, combination):
    selected = handover.read_combination(combination, "c" * 40, "d" * 40, mode="main")
    assert selected["epsm_core"]["revision"] == "c" * 40
    assert selected["epsm_viewer"]["revision"] == "d" * 40


@pytest.mark.parametrize("mode", ["pinned", "main"])
@pytest.mark.parametrize("revision", ["main", "self", "", "a" * 39])
def test_moving_or_missing_source_identity_is_not_release_evidence(
    handover, combination, revision, mode
):
    with pytest.raises(RuntimeError, match="SHA-40"):
        handover.read_combination(combination, revision, "b" * 40, mode=mode)


def test_missing_display_entry_fails_before_importing_packages(handover, combination):
    combination.write_text('{"packages": {}}')
    with pytest.raises(RuntimeError, match="epsm_core|epsm_viewer"):
        handover.read_combination(combination, "a" * 40, "b" * 40)


def test_installed_version_must_match_manifest(handover, monkeypatch):
    monkeypatch.setattr(handover.metadata, "version", lambda name: "0.7.1")
    with pytest.raises(RuntimeError, match="version.*manifest"):
        handover.installed_package(
            "epsm_core", {"version": "0.8.0", "revision": "a" * 40}
        )


@pytest.mark.parametrize("mode", ["pinned", "main"])
@pytest.mark.parametrize("violation", ["editable", "source"])
def test_editable_or_source_package_is_not_an_installed_wheel_gate(
    handover, monkeypatch, mode, violation
):
    monkeypatch.setattr(handover.metadata, "version", lambda name: "0.8.0")
    monkeypatch.setattr(
        handover.importlib,
        "import_module",
        lambda name: SimpleNamespace(
            __file__=(
                "/source/src/epsm_core/__init__.py"
                if violation == "source"
                else "/environment/site-packages/epsm_core/__init__.py"
            )
        ),
    )
    monkeypatch.setattr(
        handover.metadata,
        "distribution",
        lambda name: SimpleNamespace(
            read_text=lambda path: json.dumps(
                {"dir_info": {"editable": violation == "editable"}}
            )
        ),
    )
    with pytest.raises(RuntimeError, match="Installed wheel required"):
        handover.installed_package(
            "epsm_core", {"version": "0.8.0", "revision": "a" * 40}, mode=mode
        )


def test_main_records_actual_installed_version(handover, monkeypatch):
    monkeypatch.setattr(handover.metadata, "version", lambda name: "0.9.0")
    monkeypatch.setattr(
        handover.importlib,
        "import_module",
        lambda name: SimpleNamespace(
            __file__="/environment/site-packages/epsm_core/__init__.py"
        ),
    )
    monkeypatch.setattr(
        handover.metadata,
        "distribution",
        lambda name: SimpleNamespace(read_text=lambda path: None),
    )
    observed = handover.installed_package(
        "epsm_core", {"version": "0.8.0", "revision": "c" * 40}, mode="main"
    )
    assert observed["version"] == "0.9.0"
    assert observed["revision"] == "c" * 40
    assert observed["editable"] is False


def test_javascript_failure_is_required_failure_without_a_fallback(
    handover, tmp_path, monkeypatch
):
    (tmp_path / "package.json").write_text(
        '{"name":"@sb-chalmers/epsm-viewer","version":"0.1.0"}'
    )

    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(
            1, args[0], stderr="Unsupported scene schema"
        )

    monkeypatch.setattr(handover.subprocess, "run", fail)
    with pytest.raises(RuntimeError, match="JavaScript.*Unsupported scene schema"):
        handover.prepare_javascript_scene({"objects": []}, tmp_path, "node", "0.1.0")


def test_javascript_cannot_claim_success_after_losing_object_identity(
    handover, tmp_path, monkeypatch
):
    (tmp_path / "package.json").write_text(
        '{"name":"@sb-chalmers/epsm-viewer","version":"0.1.0"}'
    )
    result = subprocess.CompletedProcess(
        [],
        0,
        json.dumps(
            {
                "schema": "epsm.scene/1",
                "units": "m",
                "up_axis": "Z",
                "object_ids": ["different"],
                "triangle_count": 2,
                "node_version": "v22.0.0",
            }
        ),
        "",
    )
    monkeypatch.setattr(handover.subprocess, "run", lambda *args, **kwargs: result)
    scene = {
        "schema": "epsm.scene/1",
        "units": "m",
        "up_axis": "Z",
        "objects": [{"id": "wall"}],
    }
    with pytest.raises(RuntimeError, match="identit"):
        handover.prepare_javascript_scene(scene, tmp_path, "node", "0.1.0")


def test_failed_required_check_writes_failure_receipt(handover, tmp_path, monkeypatch):
    def fail(args):
        raise RuntimeError("Required Node prerequisite unavailable")

    monkeypatch.setattr(handover, "run_handover", fail)
    output = tmp_path / "evidence/viewer.json"
    status = handover.main(
        [
            "--viewer-javascript-root",
            str(tmp_path),
            "--core-revision",
            "a" * 40,
            "--viewer-revision",
            "b" * 40,
            "--output",
            str(output),
        ]
    )
    assert status == 1
    receipt = json.loads(output.read_text())
    assert receipt["status"] == "failed"
    assert receipt["mode"] == "pinned"
    assert "Node prerequisite" in receipt["error"]
