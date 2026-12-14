# Contributing to EPSM

Thank you for helping. A good contribution can be small: a clearer example, a test
for a bug, a better error message or one well-defined feature.

EPSM follows the shared EPSM developer handbook. Read these before you start:

- [Contributing to EPSM](https://github.com/SB-Chalmers/epsm_development/blob/dev/CONTRIBUTING.md):
  how to choose a task, work from a test and send a change
- [Contributing as an outside researcher](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/contributing-for-researchers.md):
  which package owns what, and what a change to scientific values needs
- [Writing for people](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/writing-guide.md)
  and [engineering style](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/engineering-style.md)
- [Branches and releases](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/branches-and-releases.md)

## In this repository

1. Open an issue that describes the change.
2. Start a `feature/<what-it-does>` branch from `dev`.
3. Install with `python -m pip install -e ".[dev]"`. Sibling packages are pinned in `compatibility.json`.
4. Check your change with `ruff check src` and `python -m pytest`.
5. Add a user-facing entry under `# Unreleased` in `RELEASE_NOTES.md`.
6. Open a pull request into `dev`.
