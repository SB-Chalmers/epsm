#!/usr/bin/env bash
# Dev integration check: install the current `dev` head of every EPSM package
# into one environment and run each package's test suite against the others.
#
#   bash scripts/dev_integration.sh [options] [PACKAGE ...]
#
# Each package's own CI installs its siblings from released wheels, so it never
# sees two `dev` heads together. This script does. With no PACKAGE it tests all
# of them; every package is installed either way, because the suites import
# each other.
#
# Options:
#   --work DIR     working directory for clones, the environment, logs and
#                  reports (default: .dev-integration in the current directory)
#   --branch NAME  branch to test in every repository (default: dev)
#   --clones DIR   use the clones already in DIR (one folder per package)
#                  as they are: no fetch, no checkout
#   --no-install   rerun suites with the sources and environment of the
#                  previous run: no fetch, no install
#
# Environment:
#   PYTHON            interpreter version for uv (default 3.13)
#   ENERGYPLUS_EXE    EnergyPlus 24.2 executable; without it the tests that
#                     need EnergyPlus skip themselves
#   SUITE_TIMEOUT     seconds allowed for one package's suite (default 1800)
#   EPSM_GIT_BASE     where the repositories live
#                     (default https://github.com/SB-Chalmers)
#
# smhi2epw runs without its `network`, `energyplus` and `fwg` tests, as in its
# own check (see `markers` below).
#
# Needs git, uv, Node.js 22 with npm (the Viewer bundle) and a Rust toolchain
# (epsm_rc builds from source). The summary
# is printed and written to WORK/summary.md, and to the GitHub job summary when
# run in Actions. The exit status is 1 when any suite fails.
set -euo pipefail

all_packages="epsm_data smhi2epw epsm_core epsm_lca epsm_rc epsm_db epsm_workflows epsm_studies epsm_viewer epsm"
declare -A extras=(
  [epsm]="dev,rc,database,workflows"
  [epsm_core]="dev,geometry,gis,pv,results"
  [epsm_data]="dev,honeybee"
  [epsm_rc]="dev,heatpump,platform"
  [epsm_lca]="dev,plot,tables"
  [epsm_db]="test,epsm,catalogue"
  [epsm_workflows]="dev,campaign,epsm"
  [epsm_studies]="dev,workflows,results"
  [smhi2epw]="dev,test"
  [epsm_viewer]="test,notebook"
)

# Tests a package gates behind markers that need more than the packages. smhi2epw's
# own check leaves these out: `fwg` needs two FWG JARs and Java, `energyplus` needs
# its own pinned EnergyPlus build (24.2.0-94a887817b, not the build the other
# packages use) and `network` needs live SMHI and Open-Meteo.
declare -A markers=(
  [smhi2epw]="not network and not energyplus and not fwg"
)

work=.dev-integration branch=dev clones="" install=1 selected=()
while [ $# -gt 0 ]; do
  case "$1" in
    --work) work=$2; shift 2 ;;
    --branch) branch=$2; shift 2 ;;
    --clones) clones=$2; shift 2 ;;
    --no-install) install=0; shift ;;
    -h|--help) sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) selected+=("$1"); shift ;;
  esac
done
for p in "${selected[@]}"; do
  [[ " $all_packages " == *" $p "* ]] || { echo "unknown package: $p" >&2; exit 2; }
done
[ ${#selected[@]} -gt 0 ] || read -ra selected <<<"$all_packages"

mkdir -p "$work"
work=$(realpath "$work")
python=${PYTHON:-3.13}
timeout_s=${SUITE_TIMEOUT:-1800}
git_base=${EPSM_GIT_BASE:-https://github.com/SB-Chalmers}
export GIT_LFS_SKIP_SMUDGE=1

# 1. Sources: clone or update each package at the branch head.
if [ -n "$clones" ]; then
  src=$(realpath "$clones")
elif [ "$install" = 0 ]; then
  src="$work/src"
else
  src="$work/src"
  mkdir -p "$src"
  for p in $all_packages; do
    if [ -d "$src/$p/.git" ]; then
      git -C "$src/$p" fetch -q --depth 1 origin "$branch"
      git -C "$src/$p" checkout -q --force --detach FETCH_HEAD
      git -C "$src/$p" clean -qfdx
    else
      git clone -q --depth 1 --branch "$branch" "$git_base/$p.git" "$src/$p"
    fi
  done
fi
for p in $all_packages; do
  [ -f "$src/$p/pyproject.toml" ] || { echo "missing clone: $src/$p" >&2; exit 2; }
done

# The Viewer's Python package carries its built browser bundle, and an update
# of the clone removes it.
[ "$install" = 0 ] || (cd "$src/epsm_viewer" && npm ci --no-audit --no-fund && npm run build) > "$work/viewer-build.log" 2>&1 \
  || { tail -40 "$work/viewer-build.log"; echo "Viewer build failed" >&2; exit 1; }

# 2. One environment with every package installed editable from its clone, so
#    no sibling comes from PyPI or a release wheel.
venv="$work/venv"
if [ "$install" = 1 ]; then
  rm -rf "$venv"
  uv venv -q -p "$python" "$venv"
  specs=()
  for p in $all_packages; do specs+=(-e "$src/$p[${extras[$p]}]"); done
  # The Viewer's packaging tests build distributions without isolation.
  specs+=("setuptools>=77" wheel build)
  uv pip install -q --python "$venv/bin/python" "${specs[@]}" > "$work/install.log" 2>&1 \
    || { tail -40 "$work/install.log"; echo "install failed, see $work/install.log" >&2; exit 1; }
fi
"$venv/bin/python" -I - "$src" $all_packages > "$work/installed.txt" <<'PY'
import importlib.metadata as m, pathlib, sys
src = pathlib.Path(sys.argv[1])
for name in sys.argv[2:]:
    url = m.distribution(name).read_text("direct_url.json") or ""
    if str(src / name) not in url:
        sys.exit(f"{name} is not installed from {src / name}")
    print(name, m.version(name))
PY

# 3. Run each selected suite with its own log and JUnit report.
mkdir -p "$work/logs" "$work/reports"
if [ -n "${ENERGYPLUS_EXE:-}" ]; then
  export PATH="$(dirname "$ENERGYPLUS_EXE"):$PATH"
fi
declare -A status seconds
for p in "${selected[@]}"; do
  echo "== $p"
  start=$(date +%s)
  set +e
  select=()
  [ -z "${markers[$p]:-}" ] || select=(-m "${markers[$p]}")
  (cd "$src/$p" && timeout "$timeout_s" "$venv/bin/python" -m pytest tests -q -rfE --tb=short \
     -p no:cacheprovider "${select[@]}" --junitxml="$work/reports/$p.xml") > "$work/logs/$p.log" 2>&1
  status[$p]=$?
  set -e
  seconds[$p]=$(( $(date +%s) - start ))
  tail -1 "$work/logs/$p.log"
done

# 4. Summary.
summary="$work/summary.md"
{
  echo "## Dev integration ($branch heads, $(date -u '+%Y-%m-%d %H:%M UTC'))"
  echo
  echo "| Package | Commit | Passed | Failed | Skipped | Time | Result |"
  echo "| --- | --- | ---: | ---: | ---: | ---: | --- |"
  for p in "${selected[@]}"; do
    commit=$(git -C "$src/$p" rev-parse --short HEAD)
    read -r passed failed skipped < <("$venv/bin/python" -I - "$work/reports/$p.xml" <<'PY'
import sys, xml.etree.ElementTree as ET
try:
    root = ET.parse(sys.argv[1]).getroot()
except (OSError, ET.ParseError):
    print("- - -"); sys.exit()
suites = [root] if root.tag == "testsuite" else list(root)
total = sum(int(s.get("tests", 0)) for s in suites)
failed = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
skipped = sum(int(s.get("skipped", 0)) for s in suites)
print(total - failed - skipped, failed, skipped)
PY
)
    case ${status[$p]} in
      0) result=pass ;;
      124) result="timed out" ;;
      5) result="no tests" ;;
      *) result=FAIL ;;
    esac
    echo "| $p | \`$commit\` | $passed | $failed | $skipped | ${seconds[$p]} s | $result |"
  done
  echo
  echo "EnergyPlus: ${ENERGYPLUS_EXE:-not set, EnergyPlus tests skipped}. Logs: \`$work/logs/\`."
  for p in "${selected[@]}"; do
    [ -z "${markers[$p]:-}" ] || echo "$p ran with \`-m \"${markers[$p]}\"\`, as its own check does."
  done
  for p in "${selected[@]}"; do
    if [ "${status[$p]}" != 0 ]; then
      echo
      echo "<details><summary>$p failures</summary>"
      echo
      echo '```'
      grep -E '^(FAILED|ERROR) ' "$work/logs/$p.log" > "$work/logs/$p.failures" \
        && head -50 "$work/logs/$p.failures" || tail -20 "$work/logs/$p.log"
      echo '```'
      echo "</details>"
    fi
  done
} > "$summary"
cat "$summary"
[ -z "${GITHUB_STEP_SUMMARY:-}" ] || cat "$summary" >> "$GITHUB_STEP_SUMMARY"

for p in "${selected[@]}"; do
  [ "${status[$p]}" = 0 ] || exit 1
done
