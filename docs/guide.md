# epsm guide

Run commands from the repository root unless stated otherwise.

Version **0.4.0** adds portable evaluation bundles and output preflight.

EPSM connects a physical Core building, Data constructions, an energy engine and
LCA. It keeps the building state, calculation choices, energy and climate results
for each evaluation.

Existing evaluations can be saved as [portable bundles](../docs/evaluation-bundles.md)
with external arrays and checksummed relative artifacts.
Explicit [preflight and output checks](../docs/preflight-and-outputs.md) help prepare
study cases without running an engine.

To compare renovation packages for one or several buildings, start with
[Buildings, packages and results](portfolio.md) and
[How far can I trust this?](trust.md). The rest of this guide covers single
evaluations and the record route.

```python
from epsm import Building
from epsm_core import Weather

building = Building(preset="illustrative-reference")
weather = Weather.from_epw("weather.epw")
result = building.simulate(weather=weather)        # RC, the default engine
print(result.diagnostics["engine_assumptions"])     # the RC settings it used
print(result.energy.delivered_by_carrier)
print(result.lca.status, result.lca.requirements)

# The same building in EnergyPlus 24.2, installed separately:
# result = building.simulate(engine="energyplus", weather=weather)
```

This selects a teaching building. Replace its assumed inputs before a study.
`Building()` starts empty with the current Core version. `Building.from_record`
copies source evidence and leaves missing information unresolved. Portable DB
records are retained in `building.to_dict()["source_record"]["portable_record"]`,
including component heights, certificate subjects and quality findings, without
retrieval credentials. Older saved Buildings with summary-only evidence remain
readable; they do not acquire missing evidence on load. Data
constructions, services, operation, ground choices, thermal bridge uplift and
load reference area must be supplied or explicitly selected through a preset.

`simulate()`, `evaluate()` and `Portfolio.evaluate()` all use RC unless you pass
`engine="energyplus"`. Without `settings=`, RC uses the same default `RCSettings`
as `evaluate()`: the ISO 52016-1 hourly model, sensible-only heat recovery without
a supply-temperature limit, and ISO 13370 ground. RC's ISO 13370 model can't describe
some foundations, such as a basement under several building parts. Those buildings run with a simplified
ground model, the conductance multiplier, and both `portfolio.check()` and the building's
assumptions say so. Don't choose `ground_policy="conductance_multiplier"` yourself for
other buildings: it can be far off for a large slab or a heated basement. The settings are
listed in `result.diagnostics["engine_assumptions"]`; pass
`settings=RCSettings(...)` to choose them yourself. RC modelling settings are
separate from climate assessment settings. Unsupported features remain errors
unless an explicitly supported approximation is selected. EnergyPlus has its own
settings and requires a supported executable installed separately.

## Buildings from Database records (record route)

`epsm.record_assembly` is the supported way to turn `epsm_db` evidence into a model.
Install it with `pip install epsm[database]`.

```python
from epsm.record_assembly import EPSMBuilding

building, receipt = EPSMBuilding.from_record(record, weather="weather.epw")
print(receipt.completeness)      # what was observed and what was assumed, per field
result = building.simulate("outputs/one")
```

`EPSMBuilding.from_records(stock.records(), weather=...)` does the same for a
selection and returns one receipt per building, including the ones that failed.
Assembly follows the named `ModelPolicy("ubem_v1")`; each rule in the sections below
has a switch that restores the earlier behaviour. The module was called
`epsm.legacy_records` before the December 2026 release; the old name no longer
imports.

## Heating system (record route)

The heating carrier sets how heat demand becomes delivered energy. Assembly reads it
from the building's own EPC. When there is no single-building EPC, or it reports more
than one carrier, the model reports ideal heat demand only and the delivered-energy
outputs are unavailable. Pass `overrides={"heating": ...}` to name it yourself:
`district_heat`, `electric_direct`, `heat_pump` or `fuel`. The override also wins over
the EPC. The receipt records it as a caller-supplied assumption
(`receipt.identities["heating_carrier_source"] == "caller"`), with the EPC carrier when
they differ.

## Floor area and Atemp (record route)

A record model has two floor areas, and both are reported:

- **EPC Atemp**, the heated floor area measured inside the outer walls. Internal
  gains, ventilation and infiltration flows are set per m² of Atemp, and per-m²
  results use it.
- **Model floor area**, footprint × storeys on the outer outline. The envelope is
  built on this outline, so it is normally about 12 % larger than Atemp even when
  the model is right.

The geometry is never shrunk to Atemp and results are never rescaled. Instead,
`receipt.identities["floor_area_reconciliation"]` lists both areas, their ratio,
the ratio after the expected 0.88 net-to-gross factor
(`ModelPolicy.atemp_net_to_gross_area`), where each component's storey count came
from (`epc`, `override`, `height` or `area_check`) and, when the rest is more than
15 % off, the likely reasons, with a quality note. Storeys inferred from height are
the most common cause.

On the results, `evaluation.energy.floor_areas` gives the reference and model areas,
and `annual_delivered_energy_kwh_m2` and `space_heating_demand_kwh_m2` are per m² of
the reference area (Atemp on the record route, or the building's
`load_reference_area_m2`; the model area when neither is set). Core's own
`*_eui_kwh_m2` scalars are per m² of model floor area; compare buildings with the
Atemp-based values.

## Boverket energy class

```python
rated = result.energy.energy_class("multi_family", municipality_code="1480")
print(rated["etal_kwh_m2"], rated["letter"], rated["uses"], rated["not_counted"])
print(rated["assumptions"])   # hot water through the space-heating system
```

`EnergyResult.energy_class` gives Boverket's energy performance number (Etal,
kWh/m² Atemp per year) and the A to G class, under the rules in force from
1 October 2026 (BFS 2026:9 and BFS 2026:10, read through epsm_data). It counts
the delivered energy by carrier plus the energy bought for hot water through the
same heating system, which Core's delivery step reports as
`dhw_carrier_input_kwh`.

**Assumption: hot water uses the same source as space heating.** The hot water is
counted as heated by the building's space-heating system and bought as its carrier
(district heating, fuel or electricity), at that system's efficiency. A building with
a separate electric water heater, or hot water from another carrier, gets a different
Etal. Every result lists this under `assumptions`.

Comfort cooling and common-area lighting are not
modelled, so they are listed under `not_counted`, and the class can come out one
step better than a declaration's. Fgeo comes from the municipality code. A
building that buys fuel needs `fuel="renewable"` or `"fossil"`. The run's weather
should be a normal year, as for a declaration.

## Storeys from stored heights (record route)

`EPSMBuilding.from_record` uses the EPC storey count (`EgenAntalPlan`) when it gives a
floor height of 2–5 m. Otherwise it infers storeys from the LiDAR body height (the eave
for a supported pitched roof, else the representative height): `round(height / 3.0 m)`,
at least 1.

**Known issue with recent single-family heights.** The LiDAR extractor treats
unclassified points, trees included, as roof. A house built after its area was scanned,
on a plot that was wooded then, gets the tree-canopy height (7.5–24 m), and the inference
above turns a bungalow into a 3–8 storey tower. In the lake, 23–35 % of småhus built
2022–2026 have a body height of 7.5 m or more, against about 1.5 % of older houses. In
the single-family SE.07 validation cohort, 301 of 897 houses were affected, and the
median EPC Atemp ÷ modelled floor area was 0.69 (about 0.8 in older eras). See epsm_db
`docs/gis_first_lake.md`, "Known issue: heights of houses built after the LiDAR scan",
and its `height_plausibility` record findings.

**Fallback storey check (`ModelPolicy.single_family_storey_check`, on by default).**
For single-family houses whose storeys come from height (not from a valid EPC count):

- **Area anchor:** the EPC Atemp, or the Lantmäteriet register living area (`totalBoarea`)
  when there is no single-building EPC. With a reported conditioned basement, 0.88 ×
  footprint is taken off Atemp first.
- **Check:** if the count is more than 3, or the anchor is below 0.6 × footprint × storeys,
  the count is replaced by clamp(round(anchor ÷ (0.88 × footprint)), 1, 3).
- **Height:** the body height becomes storeys × 3.0 m with a compact roof, because the
  stored height is not trusted.
- **Receipt:** it records the original height, the anchor and the replacement, as an
  assumption and a quality note.

In SE.07 this changes 381 of 897 houses and moves the median Atemp ÷ modelled area from
0.71 to 0.88. Older eras change by 2.5–9 % of houses. Other building types, explicit
`storeys` overrides and valid EPC storey counts are not affected.
`ModelPolicy(single_family_storey_check=False)` restores the height-only inference.

## Record models in EnergyPlus and RC (record route)

`EPSMBuilding.simulate` runs EnergyPlus on the assembled specification. To run the
same model in either engine, turn it into an authoring `epsm.Building`:

```python
model, receipt = EPSMBuilding.from_record(record, weather="weather.epw")
building = model.to_building()
result = building.simulate(weather="weather.epw")
print(result.diagnostics["engine_assumptions"])  # the RC settings it used
```

The Building carries the record model's geometry, facade, Atemp, foundation,
operation, airflow, delivery and attic or basement exchange, and the catalogue
construction set behind its envelope. RC's default settings suit a record model.

`epsm.record_assembly.record_building_differences(model, weather)` lists every value
where `building.to_spec(weather)` differs from `model.spec`, leaving out layer names,
the last floating-point digit and envelope slots no surface uses. It is empty for
flat-roof buildings and for heated basements (both routes give the floor above a
heated basement the intermediate floor, epsm_core#158). One known difference:

- **Cold attic gables:** Core builds the attic's gable walls from the external wall;
  the record model uses the roof's weather shell. This is kept on purpose, because a
  gable is usually built like the facade below it. The Building needs
  `Catalogue.weather_shell` from epsm_data (#115) for any cold attic.

## Install and examples

Python 3.11+. Install EPSM and its sibling packages from their public GitHub
repositories with the command in the [README](../README.md#getting-started),
adding `"epsm_workflows @ git+https://github.com/SB-Chalmers/epsm_workflows.git@main"`
and the `workflows` extra for optimisation. Then check the installation and run
the examples:

```sh
python -m pytest tests
python scripts/run_examples.py --integration
python examples/platform_walkthrough.py --optimise
```

Start with the [indexed worked notebooks](../examples/README.md). They cover the
building and Data, material quantities and renovation history, then actual
annual RC energy and complete renovation climate reports. The command-line
walkthrough also supports EnergyPlus and optional Workflows optimisation.
Database access is optional and is not needed by these examples.

## One shared local development environment

With the EPSM repositories checked out as siblings under `~/GitHub`, run this
once from `epsm`:

```sh
python3.12 scripts/setup_shared_venv.py
```

The script installs all local Python libraries and the updated example tools from `requirements-local.txt` in
`epsm/.venv`, checks their editable source paths and dependencies, then moves
the old `.venv` directories out of the way. It verifies each replacement link
before deleting its old directory. Core, Data, DB, Development, RC, LCA,
Studies, Workflows, and `smhi2epw` then share the same interpreter. Studio
keeps its own backend environment. Re-running the script updates the shared
packages and checks existing links; `python3.12 scripts/setup_shared_venv.py
--verify-only` checks the current installation without changing it.

Use `~/GitHub/epsm/.venv/bin/python` as the Python interpreter in your editor,
or use a repository's linked `.venv/bin/python` when running its tests. For
example, from `epsm_core` run `.venv/bin/python -m pytest tests/core`. The
shared environment must stay in `epsm/.venv`, and changing package metadata
requires re-running the setup script. Python source changes are available
immediately through the editable installs. The script needs write access to
each sibling checkout to migrate its old `.venv`.

For a package-index installation, plain `pip install epsm` installs Core, Data,
LCA and RC, so the default RC engine works without extras. `pip install 'epsm[all]'`
also requests DB, Workflows, Studies, and `smhi2epw`; the `rc` extra is kept, empty,
so older `epsm[rc]` commands still work; private distributions must be
available through a configured package index. Neither command looks for local
sibling checkouts.

## Renovation climate reports

`building.assessment = AssessmentSettings(...)` controls the automatic LCA after
an energy run. `result.lca` remains the existing single-state result: cumulative
material work through that state plus that state's operational impact. Missing
factors produce an incomplete result. A failed assessment preserves successful
energy.

Use `assess_renovation` for the baseline and every recorded step. One renovate
call groups changes together; successive calls create successive steps:

```python
from epsm_lca import assess_renovation

# The worked notebooks define the building, measures and sourced factors.
step_1 = baseline.renovate(windows)
step_2 = step_1.renovate(wall_insulation)

# Run each state with the same weather and explicit engine settings.
base_run = baseline.simulate(engine="epsm_rc", weather=weather, settings=rc)
first_run = step_1.simulate(engine="epsm_rc", weather=weather, settings=rc)
final_run = step_2.simulate(engine="epsm_rc", weather=weather, settings=rc)

report = assess_renovation(step_2, assessment_settings, energy={
    0: base_run.annual_energy(),
    1: first_run.annual_energy(),
    2: final_run.annual_energy(),
})
print(report.table())
print(report.quantities(action="removed", by_material=True))
```

The snippet shows the call sequence; the notebooks supply every input.
`annual_energy()` uses the evaluation's saved state and names its source. It
refuses incomplete or non-annual energy. It never simulates or attaches old
energy to a later edited building. `AnnualEnergy.for_building(...)` is also
available for your supplied measured or assumed annual carrier values.

Each report row uses the same assessment period. It shows material impact this
step, material impact so far, this state's operational impact, total climate
impact and savings against the baseline. Energy from different states is never
added together. Existing materials are retained by default. Added and removed
quantities remain inspectable even when their climate factors are missing.

The report provides `table()`, `summary()`, JSON `save()`/`load()` and an optional
Matplotlib `plot()`. Files retain the quantities, factors and sources used in the
calculation. Saving refuses an existing file unless replacement is explicit.
Future replacements, final demolition, dated operating periods and environmental
impacts other than climate remain outside this assessment.

## Retained results and energy reuse

`building.results` is always a collection. Each evaluation retains fixed
physical inputs, weather identity and an EPW copy, quantities, renovation history,
energy choices, outputs and LCA. Edits preserve old results;
`building.results.for_current_state(building)` selects matching physical states.
A renovated child starts with empty results and inherits assessment settings.

The collection has the same four methods as every EPSM result:

```python
building.results.table()                  # main columns, one row per evaluation
building.results.to_dataframe()           # every column, for pandas
building.results.plot("energy")           # or "carbon"; returns a Matplotlib figure
building.results.export("results.xlsx")   # also .csv and .json; refuses to overwrite
```

A value that could not be calculated is empty, never zero. The `coverage_energy`
and `coverage_gwp` columns say `covered` or `incomplete`, and `missing` gives the
reasons. Hourly values are not in these tables: save them with
`evaluation.save_bundle(directory)`.
`to_dict()`/`from_dict()` preserve the building, settings, evidence and path.

The common purchased-energy coverage is **space heating and ventilation fans**.
Thermal heating demand is kept separate from purchased carrier energy. DHW,
cooling and plug loads are not silently included. Whole-building energy LCA
therefore remains incomplete until its requested coverage is supported.

`EvaluationCache(directory)` stores energy and LCA separately. Factor or period
updates reuse energy; changed physical inputs or RC choices do not. Each call
still creates a separate combined evaluation and retains its own files. EPSM
uses the packages' public APIs and configures no logging handlers; an application
can choose its own logging output.

### Run times and time limits

Each evaluation records how long its energy calculation took, in seconds:

```python
result = building.simulate(engine="energyplus", weather=weather, timeout_seconds=900)
print(result.diagnostics["run_times"])
# {'wall_seconds': 41.2, 'compile_seconds': 1.8, 'simulation_seconds': 38.9}
```

`wall_seconds` is measured around the engine call. `compile_seconds` and
`simulation_seconds` come from EnergyPlus; RC reports neither. All three are None
when the energy was reused from the cache. Compare `simulation_seconds` across
buildings to tell a slow model from a busy machine.

`timeout_seconds` limits one EnergyPlus run; Core's default is 1800 s. The limit
does not change the result, so it is not part of the energy identity. A run that
reaches it raises `epsm.energy.SimulationTimeoutError`, a Core `SimulationError`
that carries `timeout_seconds`, `elapsed_seconds` and the run directory. Large
buildings can take much longer than small ones, so set the limit per run when a
batch mixes sizes. `EPSMBuilding.simulate` on the record route does the same and
adds `wall_seconds` to the result's scalars.

For generated SMHI actual-year weather,
`Weather.from_epw(epw_path, provenance_path=receipt_path)` keeps the quality
receipt and explicit year. Typical-year files use the documented 2023 calendar
unless `calendar_year` is supplied. Each evaluation retains that weather evidence.

## Tested package combination

[compatibility.json](../compatibility.json) owns the reviewed package versions and
exact commits. The table below is generated from it. Current-main candidates are
reported separately; metadata consistency does not establish scientific integration.

See the [current tested package table](../README.md#tested-package-combination).

Core's explicit presets, ground inputs, thermal bridge choices, load reference
area and heat-gain choices survive EPSM snapshots and round trips. RC requires
explicit settings, and its corrected ventilation recovery can change previous
energy outputs. EPSM includes implementation and numerical dependency identities
in its energy cache keys. LCA 0.2.0 keeps the old automatic assessment interface,
while EPSM now exposes its full renovation report too. Recalculate earlier
teaching results after a package update; previous outputs do not establish that
the new combination works.

Explicit release verification builds and installs the supported wheel combination, records exact revisions,
and checks public handovers, real engines and notebooks on Python 3.11 and 3.13.
A manually selected main-dependency lane checks Python 3.13. Workflows is part of
the installed scientific cohort: bounded grid and six-row Jansen studies run
through both engines. Viewer has a separate Core scene handover; it is not
installed in scientific workers. Studio remains outside this package release.

EPSM owns the [platform metadata guard](../docs/platform-compatibility.md). One short
job reads package metadata and CI references weekly
and on request. It installs no scientific packages and runs no engines, notebooks
or downstream workflows. The generated report identifies constraints that cannot
be satisfied, newly available main revisions and consumer pins needing review.
Missing required source access fails explicitly.

To run the required offline cross-package handover locally, use
`python scripts/check_installed_platform.py --directory build/installed-platform`.
Add `--require-wheels` in a clean wheel environment. The check uses synthetic DB
evidence, retains shared-certificate scope and runs actual annual RC energy and
renovation LCA. It performs no live database query or provider acquisition.

## Migrating to EPSM 0.3.1

Install the coordinated Core/RC versions and refresh editable metadata after
changing source versions. Saved Buildings retain complete portable DB evidence
alongside their comparison summaries; old summary-only files remain readable.
Database 0.3.0 stock-cell conversion returns the same physical Building type as
individual records, with the old weather/policy route explicitly named legacy.

Core 0.8.0 exposes `.scene()` using `epsm.scene/1`. Replace the removed Core
`.view()` and `.widget()` methods with `epsm_viewer.view_scene(building.scene())`
and `epsm_viewer.scene_widget(building.scene())` from the separately installed
private Viewer package. Use `view_scene` as a context manager to manage its local
server. Workflows 0.3.1 requires newly prepared schema 3 plans; prepare older plans again.

The DB release boundary is a portable `BuildingRecord` with stored-height evidence.
GIS Lake is a candidate under development, not a confirmed delivery provider.
The release gate uses fixtures and requires no live database. Application adapters,
authentication, drafts, caches, permissions and jobs belong to Studio.

## Operation logging

Library calls use Python's standard `logging` module and install no console or
file output. Instrumented operations accept optional keyword-only `log_context`
with small identifier mappings; nested events carry operation and parent IDs.
INFO describes major stages; DEBUG exposes selections, conversions and caches.
Logging context does not change physical models or scientific cache inputs.

For an application using EPSM's coordinated logging setup:

```python
from epsm import configure_logging, reset_logging

configure_logging(directory="outputs/example")  # INFO stderr, DEBUG JSONL
# Run operations here.
configure_logging(enabled=False)  # Stop console and file logging.
reset_logging()  # Restore the host application's settings.
```

EPSM is needed only for this combined configuration, not for ordinary library
logging. Existing scripts can keep using `logging.basicConfig(level=logging.INFO)`.

See [the logging notebook](../examples/05_logging.ipynb), [handover example](../examples/logging_walkthrough.py) and [worker queue example](../examples/logging_workers.py).


## Coordinated logging release

Current logging release checks read the same [compatibility.json](../compatibility.json)
used by platform CI. `logging-compatibility.json` retains the earlier logging-release
record; it no longer selects current CI dependencies.
Full cross-package logging requires the instrumented collaborators. See [release notes](../RELEASE_NOTES.md).

See [archetype application](../docs/archetype-application.md) and the [geometry-first example](../examples/00_geometry_and_archetype.ipynb) for catalogue and custom authoring on an existing Building.

See [archetypes and building evidence](../docs/archetype-consumers.md) for record assembly, independent component selection and maintained stock handovers.

See [installed archetype acceptance](../docs/archetype-installed-checks.md) for authored and catalogue application checks with actual RC and EnergyPlus execution.

See [package readiness for Studio](../docs/studio-package-readiness.md) for released boundaries, acceptance evidence and private Viewer delivery.

## Development CI

Pull requests run one lightweight `ci` job. Full installed-package and engine
verification is explicitly requested before publication or for affected
integrations. See [CI scope and commands](../docs/ci.md).

## API reference

The API reference is built from the docstrings with Sphinx. Install EPSM with
its `docs` extra next to the sibling packages, then build with warnings treated
as errors:

```sh
python -m pip install -e '.[docs]'
python -m sphinx -b html -W --keep-going docs build/docs
```

Open `build/docs/index.html`. The docstring examples run with
`python -m pytest --doctest-modules src/epsm/sample.py src/epsm/packages.py src/epsm/portfolio.py src/epsm/portfolio_results.py`.
Release verification runs both, so pull requests stay on the light `ci` job.
