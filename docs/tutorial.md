# Tutorial: from buildings to a renovation decision

This tutorial follows one question from start to finish: for a few Swedish
residential buildings, which renovation package gives the most for the money and
the climate, and does it matter if the heat pump comes eight years later? Along
the way you choose buildings, check them, run a baseline, compare packages
(including a staged one), and read energy, climate impact and life-cycle cost
together with what each number covers and what was assumed.

It takes about half an hour to read and a minute to run. The code runs as a
test against the sample dataset (`tests/test_tutorial.py`), so it matches the
current release. For a shorter tour, see the
[quickstart notebook](../examples/00_quickstart.ipynb). For every option, see
[Buildings, packages and results](portfolio.md).

## Before you start

Install EPSM, which includes the RC engine, with the plotting and spreadsheet extras:

```text
pip install "epsm[examples]"
```

Then download `epsm-sample-gothenburg-2026.12.zip` from the EPSM releases. Pass
its path to `epsm.sample()`, or set `EPSM_SAMPLE` to it. The
[sample dataset page](sample-dataset.md) says what is inside and where the data
comes from. EnergyPlus is optional: RC is the default engine for `check()`,
`evaluate()` and `Building.simulate()`, and the last section shows the one-word
change that runs EnergyPlus instead.

## 1. Choose the buildings

### The sample

The sample holds three Gothenburg buildings: OpenStreetMap footprints completed
with the Data archetype for their type and construction year, plus one year of
SMHI-derived weather.

```python
import epsm

sample = epsm.sample()
print(sample)
for building in sample.buildings:
    print(building)
```

Each printout ends with the call that usually comes next. A building made from a
footprint and an archetype is a typical building of its type and age, not a
survey of the real address, and it keeps a list of everything it assumed:

```python
house = sample.buildings[0]
for note in house.assumptions:
    print("-", note)
```

The list covers the storey count and construction year when OpenStreetMap had
none, Atemp as 88 % of the outline floor area, the archetype's constructions
and window share, ground heat transfer, fan power and the heating supply. Read
it before you trust a result for a particular building.

### Your own footprints

If you know a building's outline, type, construction year and storeys, the Data
archetypes complete the rest. Footprints are in metres, in any projected
coordinate system:

```python
from epsm_core import Footprint

own = epsm.Portfolio.from_archetypes(
    [
        {"identifier": "row-house", "footprint": Footprint.rectangle(8, 10),
         "category": "single_family", "construction_year": 1965, "storeys": 2},
        {"identifier": "slab-block", "footprint": Footprint.rectangle(60, 12),
         "category": "multi_family", "construction_year": 1968, "storeys": 3},
    ],
    weather=sample.weather,
    storey_height_m=2.7,
)
print(own.assumptions["slab-block"][0])
```

Real footprints can come from GeoJSON, a GIS file or OpenStreetMap through
`epsm_core.gis` (install `epsm_core[gis]`).

### Buildings from the national database

With access to an EPSM building database (`pip install "epsm[database]"` and a
connection in `EPSM_DATABASE_URL`), a selection becomes a portfolio in the same
way. This step is not run here, because it needs the database:

<!-- not run: needs an epsm_db database -->
```python
from epsm_db import Database

stock = Database(snapshot="2026.12").stock(municipality="1480")
portfolio = epsm.Portfolio.from_stock(stock, weather=sample.weather, detail="record")
print(portfolio.skipped)  # records that could not become a building, with the reason
```

`detail="record"` uses what the records measured, such as roof shapes,
basements, the EPC's Atemp, ventilation and heating carrier, and lists what it
still had to assume. `detail="simple"` treats each record like a footprint with
an archetype. See [the record route](guide.md#buildings-from-database-records-record-route).
[Select buildings for a study](https://github.com/SB-Chalmers/epsm_db/blob/dev/docs/multi_building_selection.md)
covers pinning a snapshot, choosing an area, checking coverage and what to
record for the paper trail.

The rest of the tutorial uses the sample.

## 2. Check before you run

```python
portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
report = portfolio.check()
print(report)
```

`check()` asks the engine whether each building has every input it needs. It
runs nothing and takes a fraction of a second. A building that is not ready
names what is missing. `evaluate()` still runs the others and gives that
building the status `not ready`, so one gap never stops a study.

## 3. Choose the packages

A package is a list of measures from the Data renovation catalogue. Four
standard packages are ready-made (`envelope`, `windows_ftx`, `deep` and
`heat_pump`), and you can name the measures yourself:

```python
envelope = epsm.RenovationPackage.standard("envelope")
heat_pump = epsm.RenovationPackage.standard("heat_pump")
windows = epsm.RenovationPackage("New windows", ["replace_window.u_0_90"])

staged = epsm.StagedPackage(
    "Envelope, then heat pump", [(2027, envelope), (2035, heat_pump)]
)
print(staged)
```

A staged package carries out its packages in the calendar years you give. In
2027 the envelope is insulated and in 2035 a heat pump replaces the existing
heat supply. A measure that does not fit a building, such as attic insulation
on a flat roof, is skipped for that building and reported, not silently
dropped.

## 4. Evaluate

```python
results = portfolio.evaluate(
    [windows, envelope, staged],
    period=(2027, 2076),
    factors={"district_heat": 0.056, "electricity": 0.037},
    prices={"district_heat": 1.10, "electricity": 1.80},
    directory="outputs/tutorial",
)
print(results)
```

`evaluate()` runs each building's baseline (the building as it is) once, then
each package and each stage, and assesses climate impact and cost over the
50 years from 2027 to 2076.

- `factors` are climate factors per energy carrier in kg CO2e/kWh, here
  Boverket's climate-declaration values for district heating and electricity.
- `prices` are energy prices per kWh, here round teaching values in SEK. Replace
  them with your own.

Both are held constant over the period, and the results say so. Without them,
operational climate impact and energy cost stay incomplete: EPSM never fills in
a number you did not give. Costs are discounted at 3 % real, as in the EU
cost-optimal method. Investment prices come from the catalogue, moved to one
price year with Data's construction cost indices.

## 5. Read the results

### The summary

```python
results.table()
```

There is one row per building and package, and one per stage of a staged
package. The first row of each building is the baseline.

- `delivered_kwh_m2` is the delivered energy per m² Atemp for space heating and
  ventilation fans in the state after that row's work.
- `carbon_total_kgco2e` and `global_cost` cover the whole period.
- `coverage` says whether every part of the row could be calculated.

On a staged package, each row covers the pathway up to that stage. The
`Envelope` row of the staged package is the envelope alone. The `Heat pump` row
is the whole pathway: envelope in 2027, heat pump from 2035, and both for the
rest of the period. **Compare the last stage of a staged package with the
other packages.**

### Energy, climate impact and cost

```python
results.table("energy")
results.table("carbon")
results.table("cost")
```

The climate view splits the total into life-cycle modules (EN 15978):

| Column | Module |
| --- | --- |
| `carbon_a1_a5_kgco2e` | Production, transport and installation of the work |
| `carbon_b4_kgco2e` | Replacements within the period, for example windows that reach the end of their service life |
| `carbon_b6_kgco2e` | Operational energy over the period |
| `carbon_c_kgco2e` | Removal and waste treatment of what the work took out |

The baseline has replacements too: its existing windows, heat generator and
ventilation unit are replaced when their service lives end. A package that
renews them early saves those later replacements. `carbon_payback_years` says
from when lower operational emissions have repaid the package's own emissions,
its replacements included and the baseline's replacements taken off.

The cost view gives investment, the present values of energy and replacements,
the residual value of components with service life left in 2076, and
`global_cost`, their sum (EN 15459). A lower global cost than the baseline means
the package pays for itself over the period. `cost_payback_years` says when the
discounted energy cost savings have repaid the investment. It is blank when they
do not within the period, which is common for envelope work on its own.

To see one building, or one package across all buildings, filter first:

```python
results.filter(building="multi-family-1950s").table("carbon")
results.filter(package="Envelope, then heat pump").table("cost")
```

### How far each row can be trusted

```python
results.table("trust")
```

- `coverage` and the `coverage_*` columns say, part by part, whether a value is
  covered, incomplete or excluded.
- `missing` names what an incomplete part lacks: a factor, a price or a measure
  without a cost estimate.
- `not_applicable` lists measures that did not fit the building.
- `assumptions` lists everything the row assumed.
- `provenance_id` identifies the exact inputs.

A dash is an unknown value, never a zero, and a total is shown only when every
part of it is known. See [How far can I trust this?](trust.md) before you quote
a number, and [How the results were checked](validation.md) for the evidence
behind the engines, weather, archetypes and costs.

## 6. Plot and export

```python
figure = results.plot("cost")
figure.savefig("outputs/tutorial/cost.png", dpi=150)
results.plot("carbon")
results.plot("energy")
```

Each plot has one panel per building. The cost plot stacks the present values of
investment, energy and replacements, shows residual value below zero and marks
the global cost.

```python
results.export("outputs/tutorial/results.xlsx", overwrite=True)
frame = results.to_dataframe()
```

The Excel file has one sheet of results, one that explains every column and one
with the settings, so it can be read without this page. `.csv` and `.json` work
too. `to_dataframe()` returns every column as a pandas DataFrame for your own
analysis.

## 7. One building in more detail

Everything above works on a single building:

```python
house_results = house.evaluate(
    [heat_pump],
    weather=sample.weather,
    factors={"district_heat": 0.056, "electricity": 0.037},
    prices={"district_heat": 1.10, "electricity": 1.80},
    directory="outputs/tutorial/house",
)
house_results.table("energy")
```

To see a staged renovation at the level of building elements (which layers each
step adds, which equipment it removes and the materials that leave in each year),
read [A staged renovation of one house](https://github.com/SB-Chalmers/epsm_core/blob/dev/docs/staged-renovation.md)
in EPSM Core. To work with catalogue gaps, price years and end of life in the
climate and cost assessment, read the EPSM LCA how-to
[Catalogue gaps, price year and end of life](https://github.com/SB-Chalmers/epsm_lca/blob/dev/docs/catalogue-prices-and-end-of-life.md).

## 8. The same study with EnergyPlus

RC is fast and suits comparing many buildings. EnergyPlus is the detailed
reference. Only the engine changes. This needs EnergyPlus 24.2 (set
`ENERGYPLUS_EXE` if it is not on the path) and takes a few minutes, so it is not
run here:

<!-- not run: needs EnergyPlus -->
```python
detailed = portfolio.evaluate(
    [windows, envelope, staged],
    engine="energyplus",
    period=(2027, 2076),
    factors={"district_heat": 0.056, "electricity": 0.037},
    prices={"district_heat": 1.10, "electricity": 1.80},
    workers=3,
)
```

In a script rather than a notebook, `workers` needs the code to be under
`if __name__ == "__main__":`.

[How far can I trust this?](trust.md#engines) explains how far the two engines
agree.

## Many buildings

For hundreds of buildings, runs that must resume after a stop, or a study on
Vera, run the same packages with `evaluate_portfolio` in EPSM Workflows. It
gives the same results object, so everything above applies. See
[Package studies at scale](https://github.com/SB-Chalmers/epsm_workflows/blob/dev/docs/package-studies-at-scale.md).
To state a research question once, with its packages and every choice that
changes the answer, and to compare packages per m² against each building's
baseline, use the `PackageComparison` protocol in EPSM Studies. See
[Comparing renovation packages](https://github.com/SB-Chalmers/epsm_studies/blob/dev/docs/package-comparison.md).

## Where next

- [Buildings, packages and results](portfolio.md): every option of `evaluate()`
  and every results view.
- [How far can I trust this?](trust.md): status, coverage and assumptions.
- [How the results were checked](validation.md): RC against EnergyPlus, weather,
  archetypes, sourced and assumed inputs, and costs.
- [Using EPSM Data in a study](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/using-data-in-a-study.md):
  archetypes, measures and packages, sourced and assumed values, the cost model
  and its calibration status, EPD values and fallbacks, and opt-ins such as
  measured office gains and stacked zoning.
- [Weather for a study](https://github.com/SB-Chalmers/smhi2epw/blob/dev/docs/weather-for-a-study.md):
  actual or typical year, building a file for a site, reading EPWs, and how well
  a typical year matches its record.
- [Look at a building and its results](https://github.com/SB-Chalmers/epsm_viewer/blob/dev/docs/view-a-building.md):
  3D in a notebook, colouring by a result, and the zone uses of mixed-use buildings.
- [Sample dataset](sample-dataset.md): what is in it and where it comes from.
- [Worked notebooks](../examples/README.md): geometry, archetypes, materials and
  measured energy.
