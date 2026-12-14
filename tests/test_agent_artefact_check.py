# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sanjay Somanath
# agent-artefact-check: skip-file
"""The shared artefact check flags agent files and wording, and nothing else."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_agent_artefacts.py"


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("check_agent_artefacts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def repository(tmp_path, files):
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return tmp_path


def test_clean_tree_passes(check, tmp_path, monkeypatch):
    monkeypatch.chdir(repository(tmp_path, {"README.md": "Energy models.\n"}))
    assert check.main([]) == 0


@pytest.mark.parametrize(
    "files, expected",
    [
        ({"CLAUDE.md": "rules\n"}, "agent instruction file"),
        ({".claude/settings.json": "{}\n"}, "agent settings folder"),
        ({"notes/VERA_HANDOFF.md": "text\n"}, "handoff file name"),
        ({"archive/old.py": "x = 1\n"}, "archive or import folder"),
        ({"src/io.py": "# Author: OpenAI Codex\n"}, "agent wording"),
        ({"docs/guide.md": "Start a coding agent on a branch.\n"}, "agent wording"),
    ],
)
def test_artefacts_are_reported(check, tmp_path, monkeypatch, capsys, files, expected):
    monkeypatch.chdir(repository(tmp_path, files))
    assert check.main([]) == 1
    assert expected in capsys.readouterr().out


def test_allow_marker_and_skip_option(check, tmp_path, monkeypatch):
    files = {
        "a.md": "Named for the codex format. agent-artefact-check: allow\n",
        "b.md": "The LLM part.\n",
    }
    monkeypatch.chdir(repository(tmp_path, files))
    assert check.main(["--skip", "b.md"]) == 0
