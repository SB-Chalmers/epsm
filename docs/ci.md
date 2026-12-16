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
