# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sanjay Somanath
# agent-artefact-check: skip-file
"""Fail when a repository contains coding-agent or session artefacts.

The check looks at tracked files only. It reports agent instruction files,
handoff notes, archive and import folders, and wording that names coding
assistants or their sessions. Run it from the repository root::

    python check_agent_artefacts.py

Exit status is 0 when the tree is clean and 1 otherwise. A line that contains
``agent-artefact-check: allow`` is not checked, and a file whose first five
lines contain ``agent-artefact-check: skip-file`` is skipped entirely; keep both
for files that must name the patterns, such as this script.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import PurePosixPath

FORBIDDEN_PATHS = [
    (re.compile(r"(^|/)CLAUDE\.md$"), "agent instruction file"),
    (re.compile(r"(^|/)\.(claude|codex|cursor|aider[^/]*)(/|$)"), "agent settings folder"),
    (re.compile(r"(^|/)\.github/copilot-instructions\.md$"), "agent instruction file"),
    (re.compile(r"hand-?off", re.IGNORECASE), "handoff file name"),
    (re.compile(r"^(archive|imports)/"), "archive or import folder"),
]

FORBIDDEN_WORDS = re.compile(
    r"\b("
    r"claude|codex|chatgpt|openai|anthropic|copilot|gemini cli|cursor ai"
    r"|llms?|large language models?"
    r"|coding agents?|ai agents?|ai assistants?|agent sessions?"
    r"|session logs?|handoff notes?"
    r")\b",
    re.IGNORECASE,
)

ALLOW_MARKER = "agent-artefact-check: allow"
SKIP_FILE_MARKER = "agent-artefact-check: skip-file"
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".parquet",
    ".epw", ".xlsx", ".xls", ".whl", ".so", ".dll", ".woff", ".woff2", ".ttf",
}


def tracked_files() -> list[str]:
    """Return the repository's tracked paths, relative to its root."""
    out = subprocess.run(
        ["git", "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    return [p for p in out.decode().split("\0") if p]


def scan(paths: list[str], skip: set[str]) -> list[str]:
    """Return one message per artefact found in ``paths``.

    Parameters
    ----------
    paths : list of str
        Repository-relative paths to check.
    skip : set of str
        Paths to leave out.

    Returns
    -------
    list of str
        ``path: reason`` or ``path:line: reason`` messages, empty when clean.
    """
    problems = []
    for path in paths:
        if path in skip:
            continue
        for pattern, reason in FORBIDDEN_PATHS:
            if pattern.search(path):
                problems.append(f"{path}: {reason}")
                break
        if PurePosixPath(path).suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                lines = handle.readlines()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        if any(SKIP_FILE_MARKER in line for line in lines[:5]):
            continue
        for number, line in enumerate(lines, start=1):
            if ALLOW_MARKER in line:
                continue
            match = FORBIDDEN_WORDS.search(line)
            if match:
                problems.append(f"{path}:{number}: agent wording '{match.group(0)}'")
    return problems


def main(argv: list[str] | None = None) -> int:
    """Run the check on the current repository and return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--skip", action="append", default=[],
        help="Tracked path to leave out of the check (repeatable).",
    )
    args = parser.parse_args(argv)
    problems = scan(tracked_files(), set(args.skip))
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} agent or session artefact(s) found.", file=sys.stderr)
        return 1
    print("No agent or session artefacts found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
