# Next release (unreleased)

Changes on `dev` since 0.8.0rc1. Physical model inputs are unchanged unless a section says otherwise.

## Courtyard buildings use RC's usual ground model

- **Results of courtyard buildings change with RC.** Buildings with an enclosed courtyard
  now use the ISO 13370 ground model, so `check()` no longer warns about them. The heating
  of an example school from 1930 falls from 228 to 177 kWh/m² (EnergyPlus gives 177). An
  example from 1995 changes by about 1 % (#353).

## Schools and preschools are used on the right days

- **Results of schools change.** A school in normal use is now closed on public holidays,
  between Christmas and Epiphany and in the summer. It used to be open on some of those
  days, because its 220 days were spread evenly over the weekdays outside 24 June to
  4 August. Heating falls by 1 to 2 % in a two-storey example in Gothenburg; yearly
  electricity does not change (#337).
- `active_dates` takes any number of days for a school or an office, and also works in
  `from_stock` and its `overrides`. It used to require exactly Sveby's 220 or 225 (#337).
- `preschool=True` gives a school building the use of a preschool, from Sveby (#336).
- `night_setpoint_c` and `closed_setpoint_c` lower a school's heating at night and on
  closed days. `systems_run="weekdays"` keeps heating and ventilation on a weekday timer
  in the breaks. The heating stays on without them (#335).
- `use="measured"` gives a school a typical Swedish school year with its breaks, a day that
  builds up and tapers off, and some electricity at night. These are EPSM assumptions that
  keep Sveby's yearly electricity, and `check()` says so (#338).

## Results that may mislead are announced

- `portfolio.check()` says which parts of a building have a use without a profile of its
  own, such as a bath, a shop or a restaurant. A generic weekday use stands in there.
  Results do not change (#340).
- `portfolio.check()` says when a record model's height is doubtful, such as a sports hall
  modelled only up to its eaves. `storey_height_m` in `from_stock` and its `overrides` sets
  the height of a record model. When the storeys fit under the recorded eaves, the recorded
  pitched roof and its attic are kept; when they reach above them, the model gets a flat
  roof. Results do not change without it (#343, #360).
- **Results of some record models change.** A non-residential building whose measured roof
  height is above its recorded ridge uses the measured height, under a flat roof. One
  reported storey stays one storey up to 15 m, as in a sports hall, when the heated area
  (Atemp) is less than 1.5 times the footprint. With a larger Atemp, or none, storeys are
  still inferred from the height (#344, #348).
- `portfolio.check()` says when a non-residential record's storeys and Atemp disagree (#348).
- RC's default ground model, ISO 13370, no longer depends on epsm_rc's install metadata.
  With old or missing metadata, epsm used a conductance multiplier without saying so
  clearly, which made heating of large buildings on a slab far too high. Such an install
  now gives the same results as a complete one, or an error that says how to install
  epsm_rc again. **If you ran studies in an environment that was updated piece by piece,
  run them again.** Results of a complete install do not change (#320).
- A foundation that RC's ISO 13370 model can't describe, such as one with a plinth,
  runs with the simplified ground model, and `check()` and the assumptions say so. Those
  buildings used to fail (#331). The guide and examples use RC's defaults instead of the
  simplified ground model (#332).
- `from_stock` reads all records before it builds the models, so a database that closes
  idle connections no longer interrupts it (#333).
- `portfolio.check()` lists warnings: measured use that is not available for a building
  type (#322), school use for preschools and universities (#323), and a heated area that
  does not fit the building (#324).
- `from_archetypes` and the simple route of `from_stock` build schools and offices, with
  assumed days in use or your own `active_dates` (#321).
- `from_stock(..., overrides={building_id: {"atemp_m2": 1200}})` replaces values of single
  buildings, the heated area included (#325).
- The error for labels or groups that match no building shows no Database identifiers, and
  one table of names can serve a part of the stock (#326).
- `evaluate(workers=...)` in a script without `if __name__ == "__main__":` says what to do
  (#327).
- The `envelope` and `deep` packages now include their roof step on flat roofs (Data's fix,
  epsm_data#225). Their results change on the sample and on flat-roofed buildings made from
  archetypes or with `detail="simple"` (all but offices from 1960), and on record models of
  flat-roofed homes. Record models of schools and offices already had the roof step. The
  verification, portfolio and trust pages give the new figures (#374, #376).
- A measure without a public example price is priced from Data's cost model when its kind
  of work has a fitted factor: roof boards, interior and basement insulation and the brick
  facing. Rows with them now have a whole cost, and their assumptions say so. The basement
  floor with screed stays unpriced (#370).
- Results say when a package ran without one of its measures because it did not fit the
  building. `repr(results)` counts such rows, every table names them under its rows,
  `results.measures_left_out` lists them and `evaluate()` logs a warning. Before, only the
  `not_applicable` column showed it, and the row was still `complete` (#369).
- The verification page has a carbon check on made-up schools, preschools and an office, with
  what the results leave out for such buildings (#367).
- An office made from an archetype no longer needs `epsm_db` for its calendar (#365).

## Studies of real buildings need less code

A study compared with energy declarations now takes a few lines and no helper code; see
[docs/portfolio.md](docs/portfolio.md#a-study-of-known-buildings-compared-with-their-energy-declarations).

- `Portfolio.from_stock(stock)` finds SMHI weather from the buildings' location and the
  year of their energy declarations. `weather=2022` chooses the year, and a file or a
  `Weather` works as before (#357).
- `epsm.renovation_options()` lists the catalogue's measures. `.pick("wall",
  material="stone wool", thickness_mm=100)` returns one for a `RenovationPackage`, and
  `.insulate("wall", layers)` uses your own materials and thicknesses. A list of options,
  such as `[[attic, flat_roof]]`, gives each building the first that fits (#358).
- `evaluate()` shows in a notebook how many buildings are done. `from_stock` logs what
  each building was built from and what was assumed, and its assumptions say the same.
  The console leaves out steps repeated for every building; the log file keeps them (#362).
- `building.view()` shows a building in 3D in a notebook, and `building.plot()` draws a
  still picture for a paper or a shared notebook (#363).
- `Portfolio.from_stock(..., use="measured")` and `from_archetypes` run buildings with
  observed use of the existing stock instead of normal use. The default stays
  `"normal"`, and its results do not change (#278).
- `results.table("epc")` and `results.plot("epc")` compare each baseline's heating with
  the building's own energy declaration, with airing and hot-water circulation added in
  their own columns, or say why a building can't be compared (#280).
- Rows show `use` and `heating_setpoint_c` (#279), and have one column per energy
  carrier: `district_heat_kwh`, `electricity_kwh`, `fuel_kwh`, and `space_heating_kwh`
  without fans (#281).
- `from_stock(..., labels={building_id: name})` shows your own names in tables and
  plots (#284).
- Tables and `portfolio.check()` start with how many buildings they cover when some were
  left out (#285).
- The simple route takes the construction year from the energy declaration when the
  register has none, so fewer records are skipped (#283).
- A mistyped option to `from_stock` gives one error that lists the valid options, not
  one failure per record (#291).
- `results.filter(package="windows_ftx")` works as well as the package's name, and a
  building or package that is not in the results raises an error that lists the names,
  instead of returning an empty table (#292).
- `results.table(groups={building: group})` and `results.table("epc", groups=...)` give
  one row per group, with means weighted by floor area, space heating alone included
  (#305). `table("epc")` shows the floor area (#286).
- A building named with `labels=` no longer shows its Database identifier in any table,
  export or skipped reason. JSON and Excel exports name the weather file without its
  folder (#298), and with `labels=` leave out its name, source and coordinates (#304).
- `table("epc")` and `plot("epc")` say up front when buildings are compared at normal
  use (#299). The printed table is narrower, its rows keep every value, and a note names
  buildings simulated far above their declaration (#301). The plot stays readable with
  many buildings.
- Record models no longer say that they have no shading neighbours when they do, and the
  note on normal use now says that it is about hot water (#300).
- `evaluate(["envelope", "deep"])` takes ready-made packages by name (#308),
  `from_stock(labels=...)` takes a pandas Series (#309), and every results table has
  `to_dataframe()` and gives a column by name, `table["difference_percent"]` (#310).
- `results.savings()` shows what each package saves in heating, climate impact and global
  cost, per building or group (#313). Rows have `heating_kwh_m2`, on the same basis as
  `table("epc")` for every package (#312), and `package_id`, the name a ready-made package
  was chosen by (#311).
- `results.compare("House A", "1960s blocks")` compares the simulated and declared heating
  of two buildings or groups (#306), and `from_stock(groups=...)` sets groups once for
  every table (#314). `results.filter(group=...)` keeps one group (#317).
- **Changed:** `from_stock(detail="record")` keeps the construction year on the building,
  so replacing its existing windows and equipment is counted, as on the simple route.
  Climate impact and global cost are higher than before for these buildings, the
  baseline included. Energy results do not change (#297).
- **Changed:** without `directory=`, `evaluate()` saves its run files in a new temporary
  folder, as the guide says, not in `outputs/epsm` in the working folder.
  `results.directory` names it. `Building.simulate()` is unchanged (#282).

## Portfolios run with weather for any calendar year

`Portfolio.from_stock(..., detail="record")` now builds its record models for the
calendar year of the weather file. It used to assume 2023, so weather for another year
failed: a leap year gave no buildings, and any other year failed in the simulation.
`EPSMBuilding.from_record` also accepts an `epsm_core.Weather` and keeps its year.
Results with 2023 weather do not change (#273).

`Portfolio.check()`, `Building.check(weather=...)` and `evaluate()` now say so when a
building's operating schedules belong to another year than the weather, and how to fix
it. Before, the check passed and the simulation then failed (#274).

## Your own measures keep their service life

`evaluate()` now uses the `service_life_years` of a `RenovationMeasure` you define
yourself, so its replacements count towards climate impact. Before, the life was ignored
and the row's replacement carbon and climate total were shown as missing. A service life
passed in `assessment={"service_lives": ...}` still takes precedence (#275).

## New platform and data model figures

The two figures in the README and the platform guide are redrawn around a building
cutaway and a wall pulled apart into its layers. They now show renovation packages,
staging and cost, with real results for a sample building instead of schematic bars.
The scripts that draw them are in `scripts/figures/` (#267). The platform figure explains
its terms for general readers and shows the planned AI surrogate, which is not part of
this release (#269). The data model figure explains its terms in the same style (#271).

## Rehearse a fresh install locally

`scripts/rehearse_fresh_install.sh WORK_DIR` builds every package's wheel at the
revisions in a compatibility manifest, installs `epsm[all,examples]` from those wheels
alone in a clean environment and runs the fresh-install journey, the README example and,
with `--notebooks`, the example notebooks. It publishes nothing and uses no CI (#262).

## The platform release is named EPSM 2026.12

`compatibility.json` has a top-level `platform` field, `"EPSM 2026.12"`, the name of
this tested package combination (D9). The metadata guard requires it, in the form
`EPSM YYYY.MM`. The README and `CITATION.cff` ask you to cite it, and the documentation
site workflow takes the name from the manifest instead of a workflow input (#106).

## RC is installed with epsm

`epsm_rc` is now a required dependency, so a plain `pip install epsm` can run the
default engine without extras. The `rc` extra stays, empty, so `pip install "epsm[rc]"`
and `epsm[rc,...]` commands still work; `epsm[all]` no longer lists RC separately (#256).

## RC is the default engine everywhere

`Building.simulate()`, `epsm.requirements.preflight()` and
`epsm.requirements.output_capabilities()` now use RC when no engine is named, as
`evaluate()`, `Portfolio.evaluate()` and `check()` already did, so the same house
gives the same numbers whichever call you use. EnergyPlus is one argument away:
`engine="energyplus"`. Without `settings=`, RC uses the same default `RCSettings` as
`evaluate()` and lists them in `evaluation.diagnostics["engine_assumptions"]` (and in
`preflight`'s `assumptions`), instead of refusing to run. Without epsm_rc installed
the error says `pip install epsm_rc` and names `engine="energyplus"`. Core's
`Building.run()` changed the same way (epsm_core#233). Code that relied on the old
EnergyPlus default must now pass `engine="energyplus"` (#247).

## One documentation site for all packages

The API reference of every EPSM package now goes on one site,
<https://sb-chalmers.github.io/epsm/>, with a landing page and each package under its own
path (`/epsm/`, `/core/`, `/data/`, `/rc/`, `/lca/`, `/db/`, `/workflows/`, `/studies/`,
`/smhi2epw/`, `/viewer/`). Each reference is built from the revision named in
`compatibility.json`, with warnings as errors. `scripts/build_docs_site.py` builds it
locally; the **Documentation site** workflow publishes it, by hand at release time only
([continuous integration](docs/ci.md#documentation-site)). (#105)

## Carbon payback counts replacements

**Changed result: `carbon_payback_years`.** Carbon payback used to compare the energy
savings with the carbon of the renovation work alone. It now also counts every replacement
in its year, less the replacements the baseline would have made by then, and gives the time
from which the savings cover everything spent so far for the rest of the period. On the
sample the envelope package on the single-family house goes from 27.6 to 42.6 years, because
its facade is renewed after 40 years, and new windows on the 1950s block go from 28.2 to 8.0
years, because the baseline would have had to renew its old windows in 2035. Totals, savings
and costs do not change. Needs epsm_lca with epsm_lca#133. (#248) The verification page works
through the window example with the simple payback alongside and gives the sources for the
rule, EN 15978 and IEA EBC Annex 56. (#253)

## Climate and cost numbers checked independently

A recomputation that shares no code with `epsm_lca` now runs as a test next to `evaluate()`.
It works from Data's raw source files and agrees with every carbon and cost column on the
sample buildings, for a window swap, the envelope package and a staged package.
[How the climate and cost numbers were checked](docs/lca-verification.md) gives the method,
a row to follow by hand and the limits of the check. The check found that facade insulation
was missing its render; Data now counts it, which raises the envelope package's carbon total
by 4 to 5 % on the sample and lowers its carbon saving (#243).

The bundled Boverket database is identical to a fresh download of version 02.07.000. A
comparison with a published study of four renovated multi-family buildings in Borlänge
reproduces its operating carbon within 1 %, and showed that `evaluate()`'s carbon payback,
which then left replacements out, was 20 to 40 % shorter than a payback that counts them (#245).
Two more published cases were added: an office retrofit whose operating carbon, totals and
payback are reproduced for every scenario, and a house renovation whose embodied carbon per
measure is within a factor of 1.7 of Boverket's values (#250). Swedish window studies were
added too: EPSM's window production value lies inside the range of 14 Swedish product
declarations, 18 % above their mean, and its simple payback of 26 to 28 years on the sample sits
beside 30 years in a published Umeå case. The trust page now says that the casing, sills and
sealant around new windows are not counted (#258).

## Measured effect of each assumption

`scripts/assumption_sensitivity.py` changes one assumption at a time and reruns RC on three
archetype buildings with three packages. The trust page now gives the measured change in
energy, carbon and global cost for each large and medium assumption, and says which ones
are not measured yet. The cheapest package did not change in any of the 25 runs (#240).
## One EnergyPlus build

The platform is tested with the official re-release of EnergyPlus 24.2.0 (tag v24.2.0a, build
94a887817b) in every package and in Studio's workers. Before, smhi2epw used the re-release and
the others the original 24.2.0. The sample buildings give the same results on both (#225).

## Every assumption behind a number

[How far can I trust this?](docs/trust.md) now lists every value that Data, Core, RC and
LCA mark as an assumption, a fallback or a proxy, grouped by how much it moves results,
and says where each one shows: in the row, in its limits, in the settings or only on that
page. Rows built from archetypes now also say where the ventilation system comes from (the
era default or the system you gave) and, for FTX, that heat recovery for units older than
2022 is an EPSM assumption: the two values that move delivered energy most (#229).

## A period in years starts in 2027

`evaluate(period=50)` now counts 50 years from 2027, the first year of the default period,
and gives the same rows as `period=(2027, 2076)`. Before, a number of years ran without
calendar years, so replacement carbon, the carbon total and the global cost were left empty.
Workflows studies with a renovation section and Studio package studies pass a number of
years, so they now give the same complete rows as `Portfolio.evaluate` (#219).

## One name per engine

Write `engine="rc"` or `engine="energyplus"` everywhere. `Building.simulate`,
`epsm.provenance.evaluation_identity` and `epsm.requirements.preflight` now accept `"rc"`
as `Portfolio.evaluate` and `check` already did. `"epsm_rc"` is the name results and study
files store for the RC engine and is still accepted. An unknown engine names the valid
choices (#215).

## First steps are easier to find

`help(epsm)` shows the first steps, from `epsm.sample()` to `results.table()`. The API
reference now documents `PortfolioResults` and `RenovationPackage.standard`. Two common
mistakes say how to fix them: a `Portfolio` without weather names the ways to get a
weather file, and a package given as text, such as `evaluate(["envelope"])`, points to
`epsm.RenovationPackage.standard("envelope")` (#213).

## Boverket energy class per result

`EnergyResult.energy_class(building_type, municipality_code=...)` gives Boverket's
energy performance number and A to G class under the rules in force from
1 October 2026. It counts delivered energy plus the energy bought for hot water,
says which uses it covers and that cooling and common-area lighting are not
modelled. It needs epsm_data with the class rules (data#182) and epsm_core that
reports `dhw_carrier_input_kwh` (core#214) (#207).

Hot water is assumed to come from the same system and carrier as space heating.
Every class result lists this under `assumptions`, and the guide and the trust page
state it (#211).

## Faster package evaluation

`Portfolio.evaluate` with RC is about 2.4 times faster: six buildings with four
ready-made packages and a staged one went from 116 s to 43 s, with identical
rows. Saved results no longer decode their whole stored JSON, hourly arrays
included, on every attribute access; each still returns detached copies. All
runs in a process now share one RC preparation cache, so the weather file and
solar preparation are read once instead of once per state.
`Building.simulate` accepts `preparation_cache=` for RC; it is not part of the
energy identity (#188).
## Check every package's dev head together

`scripts/dev_integration.sh` installs the `dev` head of every EPSM package into one
environment and runs each package's own tests against the others, with one summary
table. Each package's CI installs its siblings from released wheels and never sees this
combination. The **Dev integration** workflow runs the same script and starts only by
hand. See the handbook's
[release page](https://github.com/SB-Chalmers/epsm_development/blob/dev/docs/branches-and-releases.md#check-all-dev-heads-together). (#182)

## How the results were checked

[How the results were checked](docs/validation.md) collects the evidence behind EPSM's
results in one place: RC against EnergyPlus, the typical-year weather check, the
archetype catalogue's measured-data test, which inputs are sourced and which assumed,
and the cost model, which is not yet calibrated against a price book. It says what has
not been checked. The tutorial, `trust.md` and the README link to it. (#174)

## Researcher tutorial

[Tutorial: from buildings to a renovation decision](docs/tutorial.md) follows one study
from start to finish: choose buildings from the sample, your own footprints or the
database, check them, compare packages including a staged one, and read energy, climate
impact and life-cycle cost with their coverage and assumptions through `table()`,
`plot()` and `export()`. `tests/test_tutorial.py` runs its code on the sample dataset
(the offline stand-in, or the published zip when `EPSM_SAMPLE` points to it). (#171)

## PyPI packaging

The version is written in `pyproject.toml`, so tools can read it without building, and the
package metadata carries the README, authors, keywords, classifiers and project links.
Publishing to PyPI: tagging `v<version>` now also runs a PyPI job in
`.github/workflows/release.yml`: after the wheel combination installs, it builds the sdist
and wheel, checks them with twine and that the tag names the package version, and
publishes them to PyPI by trusted publishing (GitHub environment `pypi`, no stored token).
(#111)

Once every package is on PyPI, start the "Fresh install from PyPI" workflow by hand. It
installs `epsm[all]` on Linux, macOS and Windows with Python 3.11 and 3.13 and runs
`scripts/check_fresh_install.py` outside the repository: two archetype buildings, the
ready-made envelope package with RC and the weather file bundled with epsm_rc, and
optionally the README example on `epsm.sample()`. No EnergyPlus is needed. (#101)

## Results name their known limits

Each `evaluate()` row has a `limits` column: `uncalibrated costs`, `one-year Kiva
ground` (EnergyPlus rows), `proxy climate factors` and `fallback climate factors`
(a public value stands in for an EPD that is not fetched yet, #193), where they apply. The results
printout names them, `results.table()` explains them in a line each under the table
and points to `docs/validation.md`, and `results.limits` returns the texts. The
column is in every export (#187).

## Baselines replace what they keep, and removal work has a price

`evaluate()` now counts the like-for-like replacement of the existing windows, heat
generator and ventilation unit when their service lives end, on the baseline and on
every stage until a measure takes them out. Baseline rows therefore carry replacement
carbon (B4) and a replacement cost, and a package is credited for the replacements it
avoids. Ages are counted from `Building.construction_year`, which Portfolio buildings
now carry. A heat-pump or ventilation stage also pays for taking the old unit out.
Prices and hours come from Data's cost model (epsm_data#156) and are listed in each
row's assumptions; `replacements=False` turns the replacements off. Baseline totals
are higher than before for this reason (#168, epsm_lca#96).

## Package evaluation counts the equipment a renovation takes out

`evaluate()` now gives each building the heat generator and ventilation unit it
already has, from its heating carrier and ventilation system
(`epsm_core.measures.with_existing_equipment`, with Data's existing-equipment
products). The generator is sized from the design heat load. A heat-pump stage then
records the removed substation, boiler or heater, and a ventilation upgrade the removed
fan or air handling unit, so their end-of-life carbon is in `carbon_c_kgco2e` and in
the totals. On the sample dataset this adds 0.1 to 5 kg CO2e to those stages, and the
rows stay complete. The design outdoor temperature is now always
taken from the weather file when it is not passed, and listed as an assumption. If
none is available the generator is left out and the row's assumptions say why.
Energy results are unchanged (#164, epsm_core#182).

## Stacked use zoning for mixed-use records (opt-in)

`ModelPolicy(zoning="stacked")` gives a mixed-use record one zone per storey band with
its own programme, in place of one area-weighted blend. Non-residential uses take the
lowest storeys, starting with street-level trade, and housing goes on top. The use
shares come from the EPC heated-area shares. Without an EPC they come from the
Lantmäteriet register's main and secondary purposes, with the housing share taken from
the register living area (totalBoarea), and with no living area each non-residential
use takes one storey from the ground up. The receipt's `stacked_zoning` entry names the
rule used and each part's storeys. The default stays `"blended"`, so models and
results are unchanged unless a study asks for stacking. Single-use buildings are the
same in both modes (#160, epsm_core#123).

## Install from the public repositories

The README install now includes smhi2epw, which Core needs at 1.4 or newer, and says
how to try `dev`. The guide no longer calls the repositories private. Table cells cut
to the column width end with `…` (#154). `CONTRIBUTING.md` gives one command that
installs the siblings from `dev` for development, and the `dev` extra adds PyYAML, which
the tests need (#157).

## Discounted cost parts in evaluate() results

`evaluate()` now discounts at 3 % real by default (it was 0), the rate of the EU
cost-optimal method's macroeconomic calculation (Delegated Regulation (EU) No 244/2012).
Global cost and cost payback from earlier runs change; pass `discount_rate=0` for the
old numbers. Each row gains `investment_present_value`, `energy_present_value`,
`replacement_present_value` and `residual_value`, and `results.plot("cost")` stacks
them, with residual value below zero and a line at the global cost.

## One price year for cost estimates

The catalogue's cost estimates come from different years, which left packages that
mix them without an investment total. `evaluate()` now moves every estimate to one
price year with Data's construction cost indices: `price_year=`, the latest index
year by default. Each row states the year in its assumptions. Investment and global
cost change for measures priced in earlier years (#158).

## epsm.sample() downloads the published dataset

`epsm.sample()` with no arguments now fetches `epsm-sample-gothenburg-2026.12.zip`
from the `sample-2026.12` release when no local copy exists, checks it against the
pinned SHA-256 and caches it. On the sample buildings RC's delivered energy is within
1 % of EnergyPlus before renovation and up to 7 % lower after it (#136, #204).

## Detailed record models in a Portfolio

`Portfolio.from_stock(records, weather=..., detail="record")` builds each record as
the detailed record model (`EPSMBuilding.from_record(...).to_building()`), so stock
records with measured roofs, basements, EPC ventilation and heating run through
`check()` and `evaluate()` with either engine. The default stays the simple extruded
model (#137, #37).

## Fan power from Boverket's advice on record models and portfolios

Record models (`EPSMBuilding.from_record`) with F, FT or FTX ventilation and a heating
carrier now carry a specific fan power, so their delivered energy includes fan
electricity and is complete. The value comes from `epsm_data.ventilation_fan_power`:
Boverket's general advice to BBR section 9:6, 0.6 / 1.5 / 2.0 W per l/s for buildings
from before 2021 and 0.5 / 1.1 / 1.5 from 2021. The receipt records it in
`identities["fan_power"]` and in its assumptions. The physical hash of these models
changes; self-draught buildings are unchanged. `Portfolio.from_archetypes`,
`from_stock` and `epsm.sample()` use the same values in place of their earlier
unsourced ones (FTX was 2.0 for every year), and a self-draught building gets its fan
power from the ventilation measure that installs fans (#142, #138).
## API reference

The API reference is built from the docstrings with Sphinx (`docs/conf.py`, `docs/index.rst`,
the new `docs` extra). Release verification builds it with `-W` and runs the docstring
examples. See [docs/guide.md](docs/guide.md#api-reference) (#108).

## Portfolio, renovation packages and evaluate()

The main journey is now a few lines: `epsm.sample()` or `epsm.Portfolio` for the
buildings, `RenovationPackage` and `StagedPackage` for what to compare, and
`portfolio.evaluate(packages)` or `building.evaluate(packages, weather=...)` for
energy, climate impact and cost with either engine (RC by default). The result
has `.table()`, `.plot()`, `.export()` and `.to_dataframe()`.

- `Portfolio` takes authored buildings, footprints with Data archetypes
  (`from_archetypes`) or epsm_db stock records (`from_stock`). `check()` reports
  readiness per building.
- `RenovationPackage.standard("envelope" | "windows_ftx" | "deep" | "heat_pump")`
  gives Data's ready-made packages. A measure that does not fit a building is
  skipped and reported. Stages of a `StagedPackage` are dated by calendar year.
- Every result row carries its coverage, the reasons for missing values, the
  assumptions behind it and a provenance ID. Missing values are empty, never
  zero. See [docs/trust.md](docs/trust.md).
- `epsm.sample()` loads the public sample dataset from a path, `EPSM_SAMPLE` or
  the local cache.
- `examples/00_quickstart.ipynb` runs three buildings and three packages, one
  staged, with both engines.

With the public catalogue, the envelope and heat pump packages are complete on the
sample buildings; FTX has no cost total because its ducts and terminals are
unpriced. The `examples` extra now also installs pandas, openpyxl and
`epsm_core[gis]`. See [docs/portfolio.md](docs/portfolio.md) (#94, #95, #96, #97,
#98, #99).
## Renamed or removed

| Old name | Replacement | Issue |
| --- | --- | --- |
| `epsm.legacy_records` | `epsm.record_assembly` | #103, #133 |
| `epsm.Weather` | `epsm_core.Weather` | #146 |
| `epsm.HVACSystem`, `epsm.OperationProfile` | `epsm_core.building.HVACSystem`, `epsm_core.building.OperationProfile` | #146 |
| `epsm.AssessmentSettings`, `epsm.AnnualEnergy`, `epsm.RenovationResult`, `epsm.assess_renovation` | `epsm_lca.<name>` | #146 |
| `epsm.StageResult` | `epsm_lca.renovation_result.StageResult` | #146 |
| `epsm.EnvironmentalFactor`, `epsm.Material`, `epsm.Layer`, `epsm.Component`, `epsm.Element`, `epsm.ConstructionSet`, `epsm.Archetype` | `epsm_data.<name>` | #146 |
| `epsm.EnergyResult`, `epsm.Evaluation`, `epsm.Results` | `epsm.results.<name>` | #146 |
| `epsm.EvaluationCache` | `epsm.cache.EvaluationCache` | #146 |
| `epsm.evaluation_identity` | `epsm.provenance.evaluation_identity` | #146 |
| `epsm.load_bundle_metadata` | `epsm.io.load_bundle_metadata` | #146 |
| `epsm.preflight`, `epsm.validate_outputs`, `epsm.output_requirements`, `epsm.output_capabilities` | `epsm.requirements.<name>` | #146 |
| `epsm.ArchetypeApplicationReport` | `epsm.archetypes.ArchetypeApplicationReport` | #146 |
| `Building.simulate()`, `requirements.preflight()` and `requirements.output_capabilities()` defaulted to `engine="energyplus"` | Default is `engine="rc"`; pass `engine="energyplus"` for EnergyPlus | #247 |
| `configure_logging(package_levels={"epsm_db": ...})` also set the retired `sweden_ubem` logger; `"sweden_ubem"` as a key | Removed: `epsm_db` covers only `epsm_db` loggers, and `"sweden_ubem"` is refused as outside the managed packages | #231 |

The module that turns Database records into models is the supported path, so it has a
descriptive name and module documentation. The old name is gone, with no deprecated
alias: change `epsm.legacy_records` to `epsm.record_assembly` in imports.

The top level of `epsm` is now the agreed short list: `Building`, `Portfolio`,
`RenovationPackage`, `StagedPackage` and `sample`, plus `configure_logging` and
`reset_logging`. Every other name is imported from the module or package that owns
it, as in the table, for example `from epsm_core import Weather` and
`from epsm.results import Evaluation`. The objects are the same; only the import
line changes (#146).

## Tables, plots and exports for one building's evaluations

`building.results` now has the same four methods as the portfolio results:
`.table()` for reading, `.to_dataframe()` for pandas, `.plot("energy")` or
`.plot("carbon")`, and `.export("results.xlsx")` (also `.csv` and `.json`). There is
one row per evaluation. A value that could not be calculated is empty, never zero,
and the `missing` column says why. Printing `building.results`, an `Evaluation`, an
`EnergyResult` or an `EvaluationCache` now ends with a suggested next step (#147).

## Heating system override for records

`EPSMBuilding.from_record` accepts `overrides={"heating": "district_heat"}` (or
`electric_direct`, `heat_pump`, `fuel`) for buildings whose EPC gives no single
carrier, such as a building drawn in Studio. Without it, such buildings still get
ideal heat demand only. See "Heating system (record route)" in
[docs/guide.md](docs/guide.md) (#139).

## Public sample dataset build

`scripts/build_sample_dataset.py` builds the public sample dataset from the pinned
inputs in `datasets/sample/sample.toml`. The dataset holds three OpenStreetMap
footprints with Data archetype assignments, 2023 SMHI weather for Göteborg A from
smhi2epw, and an epsm_data catalogue export. It comes with a manifest, SHA-256
checksums and per-file licences (ODbL for footprints, CC BY 4.0 for weather). It
needs no PostGIS and no licensed data. `--check` verifies a built copy offline. See
[docs/sample-dataset.md](docs/sample-dataset.md) (#104).

## Record receipts name the ventilation that runs

When the EPC reports no ventilation system, `EPSMBuilding.from_record` used to write the
building type's default (for example F for multi-family) into `receipt.fields["ventilation"]`,
while the airflow came from the catalogue's era template (for example self-draught for
SE.01). The receipt now names the system the template runs, with `ventilation_source`
(`epc`, `caller`, `era_default`, `renovation_package` or `type_default`) and the old type
default kept as `type_default`. The archetype assignment audit no longer records the type
default as an observed system. Model inputs and physical hashes are unchanged (#58).

## Self-draught airflow rule in the receipt

Self-draught offices and schools take their natural exchange from the programme's
normal-use outdoor-air flow, only in occupied hours (about 31 % of the year for offices):
for example 0.77 ACH while occupied and about 0.24 ACH on average for an SE.01 office,
where earlier versions used a constant 0.50 ACH. Office heating per building differs from those older runs. The rule is
documented in [docs/archetype-consumers.md](docs/archetype-consumers.md#self-draught-airflow),
and `receipt.identities["airflow_rules"]` records the rule and rates each programme used (#64).

## Clear error when EnergyPlus is missing

`EPSMBuilding.from_record` checks for EnergyPlus before the preflight compile. Without it,
it raises `EnergyPlusUnavailableError`, which says to set `ENERGYPLUS_EXE`, pass
`energyplus=` or use `preflight=False`. Before, the missing executable surfaced as a
`ModelAssemblyError`, as if the building were broken. `from_records` now stops at the first
record instead of failing every building (#61).

## Run times and timeouts

`Building.simulate` records `diagnostics["run_times"]` for each evaluation: the wall-clock
time of the energy calculation and EnergyPlus's compile and simulation times, in seconds
(None when energy was reused). A new `timeout_seconds` argument sets the EnergyPlus time
limit without changing the energy identity. A run that reaches its limit raises
`epsm.energy.SimulationTimeoutError` with the limit and the elapsed time, instead of a
general `SimulationError`. `EPSMBuilding.simulate` does the same and adds `wall_seconds`
to the result's scalars (#62).

## Omitted window panes in the receipt

After the preflight compile, `receipt.identities["omitted_openings"]` lists the walls where
Core reduced or left out window panes that were too small for EnergyPlus, with Core's
reason, and a quality note says how many. With epsm_core#147, a pane below 0.0011 m² is
dropped instead of rejecting the building, as happened to one SE.02 multi-family building
with a 5.7e-4 m² window (#63).

## Record-route weather read with smhi2epw

`EPSMBuilding.from_record` no longer imports the deprecated `epsm_db.weather`. It reads the
EPW with `smhi2epw.read_epw(..., require=ENERGYPLUS_REQUIRED_FIELDS)` and builds the climate
with Core's `climate_from_epw`. Pass an EPW path; an existing `WeatherReference` still
works, and its year and checksum are kept. The receipt's weather identity has the same
keys as before. The `database` extra now includes `smhi2epw` (#128).

## Record models in both engines

`EPSMBuilding.to_building()` returns the record model as an authoring `epsm.Building`,
so `simulate(engine="energyplus" | "epsm_rc")` runs the same inputs in either engine,
with RC's simplifications stated in `RCSettings`. `record_building_differences` lists
where the Building's specification differs from the record model: nothing for flat
roofs; for cold attics, the gable walls; for heated basements, the floor at ground
level (#37). Record models are unchanged; all 32 reference buildings keep their
physical hash.

## Atemp and model floor area side by side

Record models report EPC Atemp and the model's floor area together in
`receipt.identities["floor_area_reconciliation"]`, with the ratio after an expected 0.88
net-to-gross factor, the source of each storey count and, when more than 15 % is left, the
likely reasons. Energy results gain `floor_areas`, `annual_delivered_energy_kwh_m2` and
`space_heating_demand_kwh_m2`, all per m² of the reference area (Atemp on the record
route). Geometry and absolute results are unchanged (#57).

## One self-draught rule on both routes

`Building.apply_archetype` used Data's self-draught template as given: a constant 0.5 ACH.
The record route used the programme's normal-use flow on the building's own volume and
timetable. The catalogue route now uses the record route's rule, so the same building gets
the same natural exchange either way. Self-draught buildings built from the catalogue
change: their exchange now follows their own Atemp-to-volume ratio instead of a fixed
2.5 m room height, and office and school exchange follows the occupied hours. Record-route
results are unchanged (#120).

## Fewer rejected runs

These changes were merged after 0.8.0rc1 for an rc2 that was never published:

- Neighbours placed by EPSM no longer creep back over the target after their outline is
  cleaned, and short edges left by that clip are removed. Core used to reject these
  models with "Context building … overlaps target geometry" or near-coincident vertices.
- `EPSMBuilding.simulate` turns on Core's context-shadow retry
  (`recover_context_shadows=True`) unless the caller turns it off. It acts only after a
  shadow-capacity rejection and records any approximation.
- Receipts, docs and comments describe each change in plain words instead of internal
  version numbers.

## Version from package metadata

`epsm.__version__` is read from the installed package metadata, so it always matches
`pyproject.toml` (#59).

# Release candidate 0.8.0rc1 — Sveby shading, neighbours, SE.06 later builds and type checks (25 November 2026)

A candidate for 0.8.0. The default `ubem_v1` model policy gains the nine changes below.
Results calibrated against 0.7.0 need rechecking. Each change has a `ModelPolicy` switch that
restores the earlier behaviour. The candidate combination moves to Data 0.9.0rc1
(`fc78281`) and Database 0.6.1 (`ae7e38c`); the other packages are unchanged.

## Sveby window solar shading

Record-based models (`EPSMBuilding.from_record`) previously left the window solar factor
at 1.0 for every type, while `apply_archetype` took Core's Sveby total factor (0.50 for
housing; offices and schools only when a calendar was supplied). Both routes now apply
Sveby's occupant factor for blinds and curtains by default: 0.71 for single-family houses
and offices and 0.65 for schools. Multi-family is not applied (1.0). This is a tested model
choice from a held-out comparison, not a sourced value (Sveby gives 0.71). Fixed
obstructions are modelled as geometry, so the 0.50 total is not the default.
`ModelPolicy(solar_shading=...)` and `apply_archetype(..., solar_shading=...)` accept
`"behaviour"` (default), `"total"` (0.50; schools 0.65), `None` (off, as before) or a number
in (0, 1]. Authored `building_assumptions` facade values are kept as written.

## Heat-pump COP by pump type

Heat-pump delivery passes the building's EPC heat-pump type (`epsm_db.epc_systems`) and
era to Data's `heating_delivery_template`, so the seasonal COP follows the pump type when
Data supports it (Data 0.9.0rc1: ground 2.75, exhaust air 2.4 before 2006 and 2.75 from
2006, 3.0 from 2022, air–water 2.4, air–air 2.0). With Data 0.8.0 the field average 2.75
still applies. The receipt records `heat_pump_type`.

## Single-family storey check

When a single-family house's storey count is inferred from its LiDAR height, rather than
taken from valid EPC storeys, it is checked against the EPC Atemp, or the Lantmäteriet
register living area (`totalBoarea`) when there is no EPC. With more than 3 storeys, or an
area below 0.6 of footprint × storeys, the house gets clamp(round(area / (0.88 ×
footprint)), 1, 3) storeys at the typical floor height with a compact roof, and the
receipt says so. A conditioned basement's share is taken off Atemp first. The cause is
tree canopy: unclassified LiDAR points include vegetation, so houses built after their
area was scanned, on wooded plots, got 3–8 storeys. `single_family_storey_check=False`
restores the earlier behaviour.

## Single-family slab edge and household electricity

- **Insulated slab edge beam.** An insulated single-family slab on grade with no basement
  gets a vertical edge beam (Swedish kantelement practice; EPS-bygg *Grundboken* p. 69
  gives typical edge-beam ψ of 0.25–0.06 W/mK): 100 mm of the slab's own insulation, never
  thicker than that insulation, 0.3 m below the slab. Before this, Kiva left the slab edge
  bare.
- **BEN småhus household electricity.** Single-family houses use 30 kWh/m² Atemp with 70 %
  usable as heat (BEN, BFS 2016:12, table 2:1), instead of the multi-family Sveby value of
  21 kWh/m².
- `single_family_slab_edge_insulation_m=0, single_family_household_electricity_kwh_m2=None`
  restores the earlier behaviour.

## FTX among several ventilation systems

An EPC that ticks FTX together with other systems (for example F+FTX or FT+FTX) is modelled
as FTX at the observed-FTX template. The EPC has no per-system shares, and a building with
an FTX unit recovers heat on at least part of its air; STIL2 (2005) and STIL3 (ER 2025:25)
found no exhaust-only or natural-draught offices. Before, such a certificate was
"conflicting" and the era default ran. `ventilation_conflict_ftx=False` restores the earlier behaviour.

## Shading-only neighbours

Database-backed records get the lake's building components within 100 m as shading-only
neighbours, at their representative height, with overlaps resolved tallest first and
checked against the prepared footprint. Callers can pass their own rows
(`context_rows=...`); a portable record without rows gets no context and the receipt says
so. `context_radius_m=None` turns it off.

## Single-family SE.06 later-build envelope

SE.06 covers houses built 2006–2021, but the energy
rules tightened inside that span. From 1 February 2009 (BBR 16, BFS 2008:20) electrically
heated new buildings, heat-pump småhus included, had their own lower limit (95/75/55 kWh/m²
in zones I–III, against 150/130/110), and from 2012 (BBR 19, BFS 2011:6) the other limit fell
to 130/110/90 with Um 0.50 → 0.40 W/m²K. Measured heat-pump heating halves across the era
(about 43 kWh/m² for houses built 2006–08, 21 for 2017–21), while the model's heat demand was
flat. A single-family SE.06 house in the existing state that is heat pump or direct electric
and built 2009 or later, or built 2012 or later with any carrier, now gets the SE.06 advanced
constructions, windows and airtightness (the SE.07 values) through `component_states`. Its
observed ventilation is kept. The receipt names the rule, and the archetype assignment records
each component's source. This is an as-built representative, not a renovation. The size of
the change comes from the catalogue's authored values, not a measured survey of these houses.
Caller-chosen `component_states` win. `single_family_se06_later_build=False` restores the earlier behaviour.

A pre-registered test on fresh single-family SE.06 houses supported the change; the figures
are kept with the study, not in these notes.

## School SE.06 earlier-build envelope

School SE.06 covers 2006–2021. BBR 19 (BFS 2011:6), in force from 2012, lowered the limit for
non-electric lokaler from 100 to 80 kWh/m² in zone III and Um from 0.70 to 0.60 W/m²K. Schools
built before 2012 measure clearly more heat per m² than later ones, while the model used one
envelope for all. A school SE.06 in the existing state built before 2012 now gets the school
SE.05 existing wall, roof and window (whole catalogue constructions). Its era, ventilation,
airtightness and operation stay SE.06. The receipt records `school_earlier_build`, and the
archetype assignment names the donor. The size of the change comes from the catalogue's SE.05
values, not a measured survey. Caller-chosen `component_states` turn it off for that building.
`school_se06_earlier_build=False` restores the earlier behaviour.

A pre-registered test on school SE.06 supported the change; the figures are kept with the
study, not in these notes.

## Office SE.06 earlier-build envelope

The BBR 19 limit (BFS 2011:6) behind the school rule above applies to every
non-residential building, offices included. An office SE.06 in the existing state built
before 2012 now gets the office SE.05 existing wall, roof and window, with SE.06
ventilation, airtightness and operation. The receipt records `office_earlier_build`.
`office_se06_earlier_build=False` restores the earlier behaviour. It was checked on every
stored office SE.06 building, so it is calibrated rather than validated on held-out
buildings; the figures are kept with the study.

# Release 0.7.0 — measured stock operation (21 November 2026)

Sveby normal use stays the default. `ModelPolicy(operating_standard="measured")` and
`resolve_building_archetype(..., operating_standard="measured")` select Data's
observed stock operation: the multifamily setpoint by era, a self-draught total air
change net of the building's infiltration, and office flow and hours. Uses with no
adopted value keep normal use and say so.

In the default `ubem_v1` policy, heat-pump delivery takes the seasonal COP from
Data's `heating_delivery_template`, so modelled heat-pump electricity rises by about
9 % (COP 2.75 against 3.0), and `ModelPolicy.heat_pump_cop` is removed. Ventilation and
heating carriers are read through `epsm_db.epc_systems`; on 94,189 certificates from
the lake, including 23,835 with mixed carriers, carriers are unchanged.

The supported manifest moves to Data 0.8.0 (`bfcdb4d`) and Database 0.6.0 (`121ac59`), which add
these interfaces; the core requirement is now Data 0.8.0 and the `database` extra requires
Database 0.6.0. Core 0.10.0, RC 0.12.0, LCA 0.5.0, Studies 0.5.1, Workflows 0.6.2, smhi2epw
1.3.0 and Viewer 0.1.0 are unchanged. `epsm.__version__` now matches the package version.

# Release 0.6.2 — RC 0.12.0 in the supported combination (13 November 2026)

The supported manifest moves to RC 0.12.0 (`59102e1`), LCA 0.5.0 (`0c996ac`),
Studies 0.5.1 (`2b47429`) and Workflows 0.6.2 (`7249101`). RC's default thermal
model is now ISO 52016-1 with named settings (`thermal_model`, `window_optics`,
`solar_time`, `heat_recovery`), so default RC results change: about +11 % space
heating on the illustrative reference building. Settings saved with the former
`epsm_rc_5r1c_v1` profile still load and keep their 5R1C results. Examples, the
guide and tests pass explicit airflow and ground choices to `RCSettings` instead
of the deprecated `RCSettings.from_policy(...)`, and the `rc` and `all` extras
require RC 0.12.0. Core 0.10.0, Data 0.7.0, Database 0.5.0, smhi2epw 1.3.0 and
Viewer 0.1.0 are unchanged. The measured-use and EPC-systems work on `dev`, which
needs unreleased Data and Database changes, is not part of this release.

# Release 0.6.1 — Workflows 0.6.1 in the supported combination (2 November 2026)

The supported manifest moves to Workflows 0.6.1 (`690831d`: the campaign fixes
from the first Vera smoke run — packing a `stock_diversity` study with more
than one context passes the strata check, and the campaign worker acknowledges
the RC 0.11 approximations so RC columns are populated instead of NULL). Core
0.10.0, Data 0.7.0, RC 0.11.0, LCA 0.4.0, Database 0.5.0, Studies 0.5.0,
smhi2epw 1.3.0 and Viewer 0.1.0 are unchanged. No EPSM code changes; dependency
lower bounds stay at Core 0.9.0 and Workflows 0.5.0. A Vera environment installs
the released wheels `epsm_core`, `epsm_data` and `epsm_workflows[campaign]` from
this release.

# Release 0.6.0 — Core 0.10.0 and Workflows 0.6.0 in the supported combination (31 October 2026)

The supported manifest moves to Core 0.10.0 (`8a26072`: `solve_element_insulation`
and `Building.assign_element_u_value`, material-backed U-value authoring for
physical elements, and a self-draught natural exchange set from a measured total
air change) and Workflows 0.6.0 (`0537909`: dataset authoring with owner-backed
physical bindings, bounded Vera execution and the `epsm_workflows.campaign`
training-data packer and runner, extra `campaign`, CLI `epsm-campaign`). Data
0.7.0, RC 0.11.0, LCA 0.4.0, Database 0.5.0, Studies 0.5.0, smhi2epw 1.3.0 and
Viewer 0.1.0 are unchanged. No EPSM code changes; dependency lower bounds stay at
Core 0.9.0 and Workflows 0.5.0. A Vera environment installs the released wheels
`epsm_core`, `epsm_data` and `epsm_workflows[campaign]` from this release;
Workflows 0.6.0 requires Core 0.10.0 for envelope U-value solving.

# Release 0.5.1 — Core 0.9.1 and LCA 0.4.0 in the supported combination (30 October 2026)

The supported manifest moves to Core 0.9.1 (`9a0f02f`, the installing measure
recorded per material occurrence) and LCA 0.4.0 (`62e78df`: carbon and cost
payback, discounting, factor trajectories and B4 replacements). Data 0.7.0,
RC 0.11.0, Database 0.5.0, Workflows 0.5.0, Studies 0.5.0, smhi2epw 1.3.0 and
Viewer 0.1.0 are unchanged. No EPSM code changes: `AssessmentSettings` saved by
EPSM buildings in format 1 still load, and EPSM does not read LCA renovation
reports, whose format 2 rejects older files. Dependency lower bounds stay at
Core 0.9.0 and LCA 0.3.0. Consumers that install the supported wheels from the
EPSM release pick up the new combination on their next `ci` run; LCA's
replacement-carbon checks need Core 0.9.1 and no longer skip.

# Release 0.5.0 — LoD2 catalogue handoffs (29 October 2026)

EPSM consumes the frozen LoD2 catalogue through `core_inputs` and
`resolve_building_archetype`; legacy aliases and SE.07 resolve in Data. Generic
buildings borrow the matching multifamily construction and residential
operation with the donor recorded; an explicit `BASEMENT_FLOOR` is the soil slab
and `GROUND_FLOOR` the basement ceiling; naturally ventilated programmes keep
their normal-use outdoor-air timetable as an equivalent-flow assumption. Record
assembly reads GIS-lake evidence, runs SE.07 without a renovation state, takes
each system's airflow and heat recovery from Data's ventilation templates and
window ratios from its facade assumptions, maps EPC exhaust-with-recovery by
heating carrier, and forwards the catalogue's thermal-bridge surcharge to Core.

Record assembly reads `epsm_db` directly (`epsm_db.records`, `epsm_db.enums`,
`epsm_db.weather`); the retired `sweden_ubem` package is no longer imported.

EPSM 0.5.0 requires Data 0.7.0, Core 0.9.0 and LCA 0.3.0; the `rc` extra
requires RC 0.11.0 and the `database` extra Database 0.5.0. `compatibility-candidate.json` names that cohort for the
candidate release verification. `compatibility.json` keeps the 0.4.0 supported
combination until the candidate's installed checks pass and the cohort is
released; Workflows 0.4.0 and Studies 0.4.0 declare `epsm_core<0.9`, so the
promoted manifest also needs their updated releases.

# Release 0.4.0 — study platform

Add portable, checksummed evaluation bundles with external hourly signals and retained engine-run identity. Public preflight delegates engine-owned capability checks; output validation separates thermal, delivery and assessment completeness. Existing in-memory and dictionary result interfaces remain readable.

Both engine results now capture the actual resolved physical/weather/calendar
identity at normalization. Conflicting raw or cached identities are rejected;
legacy caches without this evidence are recomputed rather than relabelled.

Preflight composes public Core/RC output discovery and rejects unsupported required
names, resolutions, scopes, inactive channels and incompatible units before
execution. Optional unavailable signals remain warnings. Core 0.8.2 supplies the
new owner descriptor handoff; extra free-text EnergyPlus variables stay explicitly
unverified rather than being advertised as guaranteed study outputs.

Cohort verification tooling builds and installs immutable wheel combinations and
records required scenario evidence. The study acceptance harness exercises paired
annual energy and complete declared renovation impacts. Candidate verification
and promotion of the supported release manifest remain separate operations.

# Release 0.3.0 — 15 October 2026

Catalogue selections and custom authored archetypes share Building.apply_archetype(), with explicit replace/fill choices, retained application reports and visible unresolved inputs. Record assembly, component-state selection and renovation handovers use the same shared definitions.

EPSM requires Data 0.6.0 and Core 0.4.0; the optional database integration requires Database 0.3.0. See [archetype application](docs/archetype-application.md), [consumer migration](docs/archetype-consumers.md) and [installed acceptance checks](docs/archetype-installed-checks.md).

Required acceptance covers installed wheels, portable exchange, saved reports, actual annual RC and EnergyPlus 24.2 execution, and fresh-kernel examples. These checks establish software integration using explicit teaching assumptions, not empirical building validation.

# Release 0.2.0 — 15 October 2026

Application-owned console and JSONL configuration, record/catalogue handoffs, evaluation caches and engine/LCA delegation.

Libraries emit through Python's standard logging without configuring output.
Instrumented operations accept optional keyword-only `log_context`; identifiers
stay separate from scientific inputs, saved models and cache keys. INFO shows
major stages; DEBUG adds decisions and timing. Standalone commands support
`--log-level`, including `OFF`, where the package provides a command.

The EPSM application configures the combined stderr and optional DEBUG JSONL
output with `configure_logging`; `enabled=False` disables both destinations.
Existing callers and supported older collaborator signatures remain supported.
No new mandatory dependency is introduced by the logging implementation.

The coordinated release was requested for manual review and local validation
because GitHub refused to start several hosted jobs due to account billing.
Hosted checks that did not run are not counted as passes. See the
[coordinated verification record](https://github.com/SB-Chalmers/epsm_development/blob/main/docs/logging-verification.md)
for exact tested revisions, executed checks and remaining limitations.
