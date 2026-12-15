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

## Issues first

Every change starts with an issue, and every pull request fixes one or more issues.

1. Open or find an issue, using a bug report or feature request template, and give
   it a kind label from the shared EPSM label set.
2. Add it to this package's roadmap issue (#117).
3. Branch from `dev` with a descriptive name, such as `feature/<what-it-does>`.
4. Open a pull request into `dev` and link each issue it resolves with `Closes #123`.
5. After the merge into `dev`, close the issue by hand with a comment that names the
   pull request. GitHub closes linked issues on its own only on `main`.

The steps and the labels are in
[issues, pull requests and labels](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/branches-and-releases.md#issues-pull-requests-and-labels).

## In this repository

1. Open an issue that describes the change.
2. Start a `feature/<what-it-does>` branch from `dev`.
3. Install for development. The EPSM sibling packages are not on PyPI
   yet, so the command installs them from their `dev` branches. `epsm_rc` compiles Rust kernels, so
   building it needs a [Rust toolchain](https://rustup.rs). `compatibility.json`
   pins the sibling versions tested for a release.

   ```sh
   python -m pip install -e ".[dev,rc,database]" \
     "smhi2epw @ git+https://github.com/SB-Chalmers/smhi2epw.git@dev" \
     "epsm_data @ git+https://github.com/SB-Chalmers/epsm_data.git@dev" \
     "epsm_core @ git+https://github.com/SB-Chalmers/epsm_core.git@dev" \
     "epsm_lca @ git+https://github.com/SB-Chalmers/epsm_lca.git@dev" \
     "epsm_rc @ git+https://github.com/SB-Chalmers/epsm_rc.git@dev" \
     "epsm_db @ git+https://github.com/SB-Chalmers/epsm_db.git@dev"
   ```

4. Check your change with `ruff check src` and `python -m pytest`. Pull requests into `dev`
   run the metadata checks and the journey tests only (Building, Portfolio, evaluate); the
   whole suite runs on pull requests into `main` and when the check is started by hand, so
   run it locally before you open the pull request.
5. Add a user-facing entry under `# Unreleased` in `RELEASE_NOTES.md`.
6. Open a pull request into `dev`.
