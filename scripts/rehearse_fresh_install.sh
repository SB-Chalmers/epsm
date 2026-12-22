#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
#
# Rehearse a fresh install from locally built wheels. Publishes nothing and
# uses no CI.
#
#   bash scripts/rehearse_fresh_install.sh [options] WORK_DIR
#
# For every package in the manifest (except the display-only Viewer) it clones
# the named revision ("self" is this checkout's HEAD), builds a wheel (maturin
# for epsm_rc), then installs "epsm[all,examples]" from that wheelhouse alone,
# with no package index, into a new virtual environment. In that environment,
# run from a directory outside any checkout, it checks:
#   - pip check, and that each package's __version__ matches its wheel;
#   - every command-line entry point answers --help;
#   - scripts/check_fresh_install.py (the researcher journey with RC);
#   - the README example on epsm.sample();
#   - with --notebooks, every example notebook (the quickstart needs EnergyPlus
#     through ENERGYPLUS_EXE).
#
# Options:
#   --manifest FILE   compatibility manifest (default: compatibility-candidate.json)
#   --python X.Y      interpreter for the clean environment (default: 3.13)
#   --notebooks       also run examples/*.ipynb
#
# Third-party wheels are downloaded once into the wheelhouse; that is the only
# step that uses a package index. Set EPSM_SAMPLE to a local sample zip to
# avoid downloading the sample dataset. Needs git, uv and cargo.
set -euo pipefail

manifest=compatibility-candidate.json
python=3.13
notebooks=0
while [ $# -gt 1 ]; do
  case "$1" in
    --manifest) manifest=$2; shift 2 ;;
    --python) python=$2; shift 2 ;;
    --notebooks) notebooks=1; shift ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
[ $# -eq 1 ] || { sed -n '6,30p' "$0" >&2; exit 2; }

repo=$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel)
manifest=$(realpath "$repo/$manifest" 2>/dev/null || realpath "$manifest")
work=$(realpath -m "$1")
case "$work/" in "$repo/"*) echo "WORK_DIR must be outside the repository" >&2; exit 2 ;; esac
rm -rf "$work"
mkdir -p "$work/clones" "$work/wheelhouse" "$work/logs" "$work/run"

step() { printf '\n== %s\n' "$*"; }

step "Clone the manifest revisions ($(basename "$manifest"))"
python3 -I - "$manifest" "$repo" "$work/clones" <<'PY'
import json, subprocess, sys
manifest, repo, clones = sys.argv[1:]
packages = json.load(open(manifest))["packages"]
for name, pin in packages.items():
    if pin.get("role") == "display":
        continue
    if pin["revision"] == "self":
        source, revision = repo, subprocess.check_output(
            ["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    else:
        source, revision = f"https://github.com/SB-Chalmers/{name}.git", pin["revision"]
    target = f"{clones}/{name}"
    subprocess.run(["git", "clone", "-q", source, target], check=True)
    subprocess.run(["git", "-C", target, "checkout", "-q", revision], check=True)
    print(f"{name:16} {pin['version']:10} {revision[:12]}")
PY
packages=$(ls "$work/clones")

step "Build wheels"
for p in $packages; do
  if [ "$p" = epsm_rc ]; then
    (cd "$work/clones/$p" && uvx maturin build --release --locked --out "$work/wheelhouse") \
      >"$work/logs/build-$p.log" 2>&1
  else
    (cd "$work/clones/$p" && uvx --from build pyproject-build --wheel --installer uv \
      -o "$work/wheelhouse" .) >"$work/logs/build-$p.log" 2>&1
  fi || { echo "Wheel build failed for $p, see $work/logs/build-$p.log" >&2; exit 1; }
done
ls "$work/wheelhouse"

step "Download third-party wheels (the only index use)"
uv venv -q --seed -p "$python" "$work/download"
"$work/download/bin/pip" download -q -d "$work/wheelhouse" --find-links "$work/wheelhouse" \
  --only-binary=:all: "epsm[all,examples]"

step "Install epsm[all,examples] from the wheelhouse only (Python $python)"
uv venv -q --seed -p "$python" "$work/venv"
"$work/venv/bin/pip" install -q --no-index --find-links "$work/wheelhouse" "epsm[all,examples]"
"$work/venv/bin/pip" check
cd "$work/run"
"$work/venv/bin/python" -I - $packages <<'PY'
import importlib, importlib.metadata as metadata, sys
for name in sys.argv[1:]:
    module = importlib.import_module(name)
    version = module.__version__
    assert version == metadata.version(name), f"{name}: __version__ {version} != wheel"
    assert "site-packages" in module.__file__, f"{name} imported from {module.__file__}"
    print(f"{name:16} {version}")
PY

step "Command-line entry points"
"$work/venv/bin/python" -I - <<'PY' > "$work/entry-points.txt"
import importlib.metadata as metadata
names = {"epsm", "epsm-core", "epsm-data", "epsm-lca", "epsm-rc", "epsm-db",
         "epsm-workflows", "epsm-studies", "smhi2epw"}
for dist in metadata.distributions():
    if dist.metadata["Name"].lower().replace("_", "-") in names:
        for entry in dist.entry_points:
            if entry.group == "console_scripts":
                print(entry.name)
PY
while read -r command; do
  "$work/venv/bin/$command" --help >/dev/null || { echo "$command --help failed" >&2; exit 1; }
  echo "$command --help"
done < "$work/entry-points.txt"

step "Researcher journey (check_fresh_install.py) and the README example"
cp "$repo/scripts/check_fresh_install.py" "$work/check_fresh_install.py"
XDG_CACHE_HOME="$work/cache" "$work/venv/bin/python" -I "$work/check_fresh_install.py" \
  --directory "$work/run/fresh-install" --sample >"$work/logs/fresh-install.log"
echo "check_fresh_install.py --sample passed (report in $work/run/fresh-install)"

if [ "$notebooks" = 1 ]; then
  step "Example notebooks"
  cp -r "$work/clones/epsm/examples" "$work/run/notebooks"
  rm -rf "$work/run/notebooks/__pycache__" "$work/run/notebooks/results"
  "$work/venv/bin/python" -m ipykernel install --prefix "$work/venv" --name python3 >/dev/null
  cd "$work/run/notebooks"
  XDG_CACHE_HOME="$work/cache" PATH="$work/venv/bin:$PATH" JUPYTER_PATH="$work/venv/share/jupyter" \
    "$work/venv/bin/python" -I - *.ipynb <<'PY'
import sys, time, nbformat
from nbclient import NotebookClient
failed = 0
for path in sys.argv[1:]:
    notebook, start = nbformat.read(path, as_version=4), time.time()
    try:
        NotebookClient(notebook, timeout=900, kernel_name="python3",
                       resources={"metadata": {"path": "."}}).execute()
        print(f"OK   {path} {time.time() - start:.0f} s")
    except Exception as error:
        failed += 1
        print(f"FAIL {path}\n{str(error)[-2000:]}")
sys.exit(failed)
PY
fi

step "Fresh install rehearsal passed"
