# Continuous integration

Pull requests into `dev` or `main` run one `ci` job on Python 3.13
(Node.js 22 for JavaScript). The development job checks this package and its
necessary dependencies; it does not certify the entire EPSM ecosystem.
The executable commands are in [.github/workflows/ci.yml](../.github/workflows/ci.yml).

Run **Release verification** explicitly before tagging or publishing a release,
and when a change needs the full engine, database, browser or installed-package
checks. Select one exact dependency cohort and keep that selection through the
release; do not use labels to change the tested dependencies. A merge or branch
synchronization does not publish a release or dispatch another full suite.

Do not retry dependency conflicts or missing credentials unchanged. Fix their
cause, then rerun only the affected checks. Preserve failing evidence.

See the [shared branch and CI policy](https://github.com/SB-Chalmers/epsm_development/blob/main/docs/branches-and-releases.md).

EPSM development checks cover compatibility metadata and acceptance-harness
contracts. Simulation identity and installed scientific handovers remain in the
full release suite, which installs their required packages.

## Fresh install from local wheels

Before publishing to PyPI, rehearse what a new user gets, without CI and without
uploading anything:

```sh
bash scripts/rehearse_fresh_install.sh /tmp/epsm-fresh                 # compatibility-candidate.json
bash scripts/rehearse_fresh_install.sh --manifest compatibility.json --python 3.11 --notebooks /tmp/epsm-fresh
```

It clones every package at the revision the manifest names (`self` is this checkout's
HEAD), builds the wheels (maturin for epsm_rc), and installs `epsm[all,examples]` from
those wheels alone, with no package index, in a new virtual environment. There it runs
`pip check`, compares each `__version__` with its wheel, calls every command-line entry
point with `--help`, and runs `scripts/check_fresh_install.py --sample` (the researcher
journey with RC and the README example) from outside any checkout. `--notebooks` also runs
the example notebooks; the quickstart needs EnergyPlus through `ENERGYPLUS_EXE`. Set
`EPSM_SAMPLE` to a local sample zip to skip the download. Third-party wheels are fetched
once into the wheelhouse; that is the only step that uses an index. It takes about five
minutes, most of it the RC build and the quickstart notebook. The **Fresh install from
PyPI** workflow runs the same journey against the published packages after release.

## Documentation site

The **Documentation site** workflow (`.github/workflows/docs-site.yml`) publishes
<https://sb-chalmers.github.io/epsm/>: a landing page and every package's Sphinx reference
under its own path. It runs only when started by hand, once per platform release, after
`compatibility.json` names the released revisions. It checks out each package at its
pinned revision, installs them together, builds each reference with `-W` and deploys the
result to GitHub Pages. Choose `compatibility-candidate.json` and turn off *publish* to try
the dev heads without changing the live site.

Build the same site locally (needs Git, `uv`, Node.js, a Rust toolchain and pandoc):

```sh
python scripts/build_docs_site.py --out build/site                 # revisions in compatibility.json
python scripts/build_docs_site.py --clones .. --out build/site     # your clones as they are
```

The script uses each package's own `docs/conf.py`; fix a failing reference in its
package. The repository's Pages source must be set to **GitHub Actions** once
(Settings → Pages).

## Agent and session artefact check

The `artefacts` job calls the handbook's shared
[artefact check](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/ci.md#artefact-check),
which every EPSM repository runs.
