# Buildings, packages and results

This page describes the main journey: choose one or several buildings, check
them, evaluate renovation packages, and compare energy, climate impact and
cost. The [quickstart notebook](../examples/00_quickstart.ipynb) runs it end to
end on the [sample dataset](sample-dataset.md).

```python
import epsm

sample = epsm.sample()
portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
portfolio.check()

envelope = epsm.RenovationPackage.standard("envelope")
heat_pump = epsm.RenovationPackage.standard("heat_pump")
staged = epsm.StagedPackage("Envelope, then heat pump", [(2027, envelope), (2035, heat_pump)])

results = portfolio.evaluate(
    [envelope, staged],
    period=(2027, 2076),
    factors={"district_heat": 0.056, "electricity": 0.037},
    prices={"district_heat": 1.10, "electricity": 1.80},
)
results.table()
results.plot("carbon")
results.export("results.xlsx")
```

A single building works the same way: `building.check()` and
`building.evaluate([envelope, staged], weather=weather)`.

## Where the buildings come from

| Source | Call | What you supply |
| --- | --- | --- |
| Buildings you authored | `Portfolio(buildings, weather=...)` | `epsm.Building` objects |
| Footprints and archetypes | `Portfolio.from_archetypes(items, weather=...)` | Per building: footprint, category, construction year and storeys |
| Database stock | `Portfolio.from_stock(stock)` | `stock = Database().stock(...)` from epsm_db; `weather=` only to choose your own |
| Sample dataset | `epsm.sample()` | Nothing |

`from_archetypes` and `from_stock` extrude each footprint by its storey count
and complete the building with the Data archetype for its category and year.
Whatever the source does not state is assumed, and every assumption is listed in
`portfolio.assumptions` and on each result row: Atemp as 88 % of the gross
floor area when not given, the storey height, the archetype's window share, the
heating supply and the fan power. A record without a construction year, storey
count or usable footprint is left out and listed in `portfolio.skipped`.

`from_stock` reads the records from the stock itself. A record holds what the Database
knows about one building. Read records yourself only to look at them or to pick some out;
`from_stock` also takes a list of them:

```python
records = [record for record in stock if record.storeys == 3]
portfolio = epsm.Portfolio.from_stock(records, weather="site-2022.epw")
```

`from_stock(stock, weather=..., detail="record")` builds the detailed record
model instead: measured roofs, basements and attics, EPC Atemp, ventilation,
heating carrier and programme shares, as described under
[the record route](guide.md#buildings-from-database-records-record-route). It
takes that route's overrides, such as `heating=` and `ventilation=`, and lists
the receipt's assumptions on each building. A record without a heating carrier
reports heat demand only, so pass `heating=` when the EPC does not give one.

### A study of known buildings, compared with their energy declarations

```python
import epsm
import pandas as pd
from epsm_db import Database

# One row per building: its Database identifier, a name and a group
buildings = pd.read_csv("buildings.csv", index_col="building_id")

# Get the buildings and set up the study
stock = Database().stock(building_ids=buildings.index)
portfolio = epsm.Portfolio.from_stock(
    stock,
    detail="record",
    use="measured",
    labels=buildings["name"],
    groups=buildings["group"],
)
portfolio.check()

# Simulate the buildings as they are and with two packages
results = portfolio.evaluate(["windows_ftx", "deep"])

# Does the model agree with the energy declarations?
results.table("epc")
results.plot("epc")

# What does each package save?
results.savings()
results.savings(groups=True)

# How does one building compare with others?
results.compare("House A", "1960s blocks")
```

`use="measured"` runs the buildings with Data's observed use of the existing stock,
which is warmer than the 21 °C of Sveby normal use. Choose it when you compare with
measured energy. The default, `use="normal"`, is for comparing renovation packages
under the same standard conditions. Building types without adopted measured values,
such as single-family houses, keep normal use. The `use` and `heating_setpoint_c`
columns show what each building ran with.

`table("epc")` compares each baseline with the building's own declaration. For
multi-family buildings it adds heat that a declaration includes and the simulation
does not, window airing and hot-water circulation, each in its own column with
sourced values from epsm_data. Nothing is fitted to the declared value. The weather is
not corrected, so use weather for the declared period where you can. A building is not
compared, and `not_compared` says why, when its declaration is shared with other
buildings, is calculated rather than measured, covers several heating carriers, or
names another heating system than the model.

The printed table has the main columns, and each row holds them all:
`results.table("epc")[0]`. When buildings are compared at normal use, a line above the
table and in the plot says how many.

`savings()` compares each package with the existing building: heating per year, and
climate impact and global cost over the period, per m² and in percent. Its heating has
airing and hot-water circulation added as in `table("epc")`, for every package. It is the
energy bought, not the heat demand: a heat pump package sets the pump's electricity
against, for example, district heat, and the pump is assumed to cover the circulation
losses at the same seasonal COP. For one group, use
`results.filter(group="1960s blocks").savings()`. A value
that is not complete, for example because a price is missing, is a dash and never zero.

`compare(first, second)` sets the simulated and the declared heating of one building or
group against another. With `package="deep"` the first is simulated with that package and
the second as it is, for example a planned renovation beside similar houses.

`labels` and `groups` take a dict or a pandas Series, by Database identifier. Group values
are means weighted by floor area, and the `buildings` column says how many are in them.
`results.table("epc", groups=True)` and `results.table(groups=True)` give the same groups.
For another grouping, pass one by building name:
`results.savings(groups={"House A": "Brick", "House B": "Concrete"})`.

When you know more about a building than its record does, say so for that building:
`from_stock(..., overrides={building_id: {"atemp_m2": 1200, "storeys": 3}})`. The other
buildings keep their own values, and the change is listed in `building.assumptions`.

To calculate further, take a column by its name, `savings["heating_saving_percent"].mean()`,
or the whole table with `savings.to_dataframe()`. Both have full precision.

`labels` gives the buildings readable names in tables, plots and exports, which then
don't show their Database identifiers. The table can name more buildings than the stock
holds, as long as every building in the stock has a name. The settings in JSON and Excel exports then also
leave out the weather file's name, source and coordinates, and keep its year and
checksum. A checksum can still be matched with a public weather file. The run files in `results.directory` hold the
full models, so don't share those. Records that can't
become a building are listed in `portfolio.check().table()`, and every results table
starts with how many buildings it covers when some are missing. `detail="record"`
reads more of each record and usually keeps more buildings than the simple route.

`from_archetypes` and `from_stock` write the operating schedules for the calendar year
of the weather file, so an actual-year file for 2022 or a leap year such as 2024 works
as it is. Those buildings belong to that year: to run them with weather for another
year, build the portfolio again with that weather. `portfolio.check()` says so when the
years differ.

### The weather

`from_stock(stock)` finds the weather itself. The place is the centre of the buildings.
The year is the calendar year that covers most of the months measured in their energy
declarations. `portfolio.assumptions` states the year and the reason. `from_archetypes`
has no records to go by, so it always needs `weather=`.

```python
portfolio = epsm.Portfolio.from_stock(stock)                           # found for you
portfolio = epsm.Portfolio.from_stock(stock, weather=2022)             # you choose the year
portfolio = epsm.Portfolio.from_stock(stock, weather="site-2022.epw")  # your own file
```

The first two use [smhi2epw](https://github.com/SB-Chalmers/smhi2epw), which comes with
`pip install "epsm[database]"`. It downloads SMHI's open data once and keeps the file in
`~/.cache/epsm/weather`. Only the centre's coordinates are sent, rounded to about 1 km.

A portfolio has one weather file. When a building lies more than 25 km from the centre,
`from_stock` stops and asks you to make one portfolio per place. When no declaration
gives a twelve-month period, it asks you for the year. Declarations often cover
different periods, so one year cannot match them all.

### Warnings to read before you evaluate

`portfolio.check()` says how many buildings have warnings, and its table starts with
them. These buildings can be simulated, but the results may mislead:

- Measured use was asked for, and there are no measured values for that building type.
- The heated area (Atemp) is less than 0.75 or more than 1.25 times the model's floor
  area. About 0.88 is usual. A wrong area changes every value per m².
- RC's ISO 13370 ground model can't describe the foundation, for example with a
  basement under several building parts. A simplified ground model is used, and heating is less certain.
- The building is a school. Its use is that of a primary or secondary school unless you
  say `preschool=True`, and records often don't tell them apart. There are no values for
  universities.
- With `detail="record"`, the model may have the wrong height. The recorded heights
  contradict each other, a non-residential building's walls end at eaves far below its
  roof, a tall storey was split into several, or the recorded storeys and heated area
  disagree. A sports hall that is open to its roof
  is a typical case. Give what you know:
  `overrides={building_id: {"storeys": 1, "storey_height_m": 7.5}}`. If the storeys
  fit under the recorded eaves, the recorded pitched roof and its attic are kept. If
  they reach above the eaves, as in a hall open to its roof, the model gets a flat roof
  at the given height. The assumptions say which.
- EPSM has no profile for a part of the building, such as a sports hall that the energy
  declaration lists as a bath, a shop or a restaurant. A generic weekday use stands in
  there, and options for schools don't change it.
- Measured use was asked for a school. See below for what it means there.

### Schools and offices

Their use follows a calendar: 220 days for a school, 235 for a preschool and 225 for an
office. When you don't give `active_dates`, a school is closed on public holidays, between
Christmas and Epiphany and in the summer, and an office is open on weekdays spread evenly
over the year. Pass your own dates when you know them, any number of them:
`active_dates=["2023-01-10", ...]`.

A school keeps its heating on all the time unless you say otherwise. These options
describe how a school is used and run. They work for all schools, or for one in
`overrides`:

```python
portfolio = epsm.Portfolio.from_stock(
    stock,
    weather="gothenburg_2023.epw",
    use="measured",
    overrides={
        school_id: {"night_setpoint_c": 18, "closed_setpoint_c": 18},
        preschool_id: {"preschool": True, "systems_run": "weekdays"},
    },
)
```

| Option | What it does |
| --- | --- |
| `preschool=True` | Use the building as a preschool, with Sveby's values for preschools |
| `night_setpoint_c=18` | Lower the heating every night until 05:00 |
| `closed_setpoint_c=18` | Lower the heating on weekends and other closed days |
| `systems_run="weekdays"` | Heating and ventilation follow a timer that runs every weekday, also in the breaks |

No measured values were found for schools, so `use="measured"` keeps Sveby's yearly
electricity and body heat and changes when they occur: a typical school year with the
Christmas, sports, Easter, autumn and summer breaks, a day that builds up and tapers off,
and some electricity at night. These are EPSM assumptions; epsm_data's
[operating profiles](https://github.com/SB-Chalmers/epsm_data/blob/main/docs/profiles.md)
explain them. The 18 °C above is a reasonable value for a school that lowers its heating.
Schools differ in this, so ask the owner when you can.

## Packages

`evaluate(["envelope", "deep"])` takes ready-made packages by name.
`RenovationPackage.standard(id)` gives one of the ready-made packages from the
Data renovation catalogue: `envelope`, `windows_ftx`, `deep` and `heat_pump`.
Build your own by picking from the list of options:

```python
options = epsm.renovation_options()
options.table("wall")                    # or options.table() for all of them

walls = options.pick("wall", material="stone wool", thickness_mm=100)
windows = options.pick("window", u_value=0.90)

package = epsm.RenovationPackage("Walls and windows", [walls, windows])
```

`options.pick("ventilation", heat_recovery=0.80)` picks new ventilation by the share of
heat it recovers. When several options match, or none, `pick` lists them so that you can be more
specific. `has_cost` in the table says whether the catalogue has a price.

Pitched and flat roofs need different measures. Put both in a list, and each building
gets the first one that fits:

```python
attic = options.pick("attic", material="stone wool", thickness_mm=300)
flat_roof = options.pick("roof", thickness_mm=250)

package = epsm.RenovationPackage("Roof", [[attic, flat_roof]])
```

### Your own material and thickness

A material gets a thickness as a layer, and the layers are added to the wall:

```python
from epsm_data import Material

Material.search_boverket("hemp")

hemp = Material.from_boverket("6000000201")
gypsum = Material.from_boverket("6000000020", conductivity=0.25)

lining = [
    hemp.layer(thickness_mm=120),
    gypsum.layer(thickness_mm=13),
]
walls = options.insulate("wall", lining, side="inside", service_life_years=40)

package = epsm.RenovationPackage("Hemp walls", [walls])
```

List the layers from the outside to the inside of the building. Boverket gives the
climate impact, the density and, for most insulation, the conductivity.
[Your own material](https://github.com/SB-Chalmers/epsm_data/blob/main/docs/authoring.md#your-own-material-layer-and-renovation)
says what is assumed and which parts you can insulate. Without `service_life_years`
the climate total is missing, and without `cost` the investment is missing.

### Measure IDs

A package also takes catalogue IDs, such as `"insulate_wall.stone_wool_100"`.

A list in place of one ID gives alternatives; the first that fits the building
is used. An unknown ID is refused before anything runs, with the closest known
IDs. A measure that does not fit a building, such as attic insulation on a flat
roof, is skipped for that building and reported in the `not_applicable` column.
When no measure of a package fits, the row has the status `not applicable`.

A package can also hold your own `epsm_data.RenovationMeasure`. Set its
`service_life_years`: its replacements within the period then count towards climate
impact, as a catalogue measure's do. Without it the row's total is shown as missing.
Your own measures are not priced, so their investment and global cost stay incomplete.

`StagedPackage(name, [(year, package), ...])` carries out packages in the given
calendar years. Each stage gets its own row. Its energy counts from that year,
and its materials and investment are dated to that year.

## Look at a building

```python
portfolio["House A"].view()    # 3D in a notebook: drag to turn, scroll to zoom
portfolio["House A"].plot()    # a still picture, for a paper or a shared notebook
```

In the 3D view, click a surface to see its area and construction. It needs
`pip install "epsm_viewer[notebook]"`. A notebook exported to HTML shows it only with an
internet connection, because Jupyter loads its widget script from the web. Use `.plot()`
for files you share. `plot(azimuth=45)` looks from the north-east, and
`.plot().savefig("house.png", dpi=300)` saves the picture. To show several buildings side
by side, give each one an axis; the building's name becomes the title:

```python
from matplotlib import pyplot

figure, axes = pyplot.subplots(1, 2)
portfolio["House A"].plot(ax=axes[0])
portfolio["House B"].plot(ax=axes[1], legend=True)
```

A shape can show which building it is, so clear the output before you share a notebook
whose buildings are private.

## Evaluate

In a notebook, `evaluate()` shows how many buildings are done. `progress=False` turns
that off.

`epsm.configure_logging()` at the top of a notebook shows a log. `from_stock` then writes
one line per building with its type, construction year, archetype, renovation state and
ventilation, and says what was assumed. The same sentence comes first among the choices in
`portfolio.assumptions`. The renovation state is `existing`, as built, unless you choose
another, because the records don't say what has been renovated.

`evaluate()` runs the baseline once per building, then each package and stage,
and assesses climate impact and cost over the period.

| Option | Default | Meaning |
| --- | --- | --- |
| `engine` | `"rc"` | `"rc"` or `"energyplus"`. EnergyPlus must be installed separately |
| `period` | `(2027, 2076)` | First and last calendar year counted. A number of years starts in 2027: `30` is `(2027, 2056)` |
| `factors` | Data's `constant` scenario | Climate factor per carrier, kg CO2e/kWh, or the name of a Data scenario. A number is held constant |
| `prices` | Data's `constant` scenario | Energy price per carrier, SEK/kWh. A number is held constant in real terms. No price trend is assumed unless you pass one |
| `discount_rate` | `0.03` | Real discount rate for present values, as in the EU cost-optimal method. Pass `0` for undiscounted costs |
| `price_year` | latest index year | Price level for the cost estimates. Each is moved from its own year with Data's construction cost indices |
| `replacements` | `True` | Count replacements within the period (B4 and its cost): the new components, and the existing windows and equipment the building keeps |
| `workers` | `1` | Buildings evaluated in parallel processes. In a script, put the code under `if __name__ == "__main__":`. A notebook doesn't need it |
| `directory` | a new temporary folder | Where the energy runs are saved; `results.directory` names it. Choose a folder to keep them |

Without `factors` or `prices`, Data's sourced constant values are used and each
row names them. A carrier that Data has no value for stays incomplete; nothing is
assumed in its place. The delivered energy covers space
heating and ventilation fans.

## Results

`results.table()` shows the summary. Other views are `"energy"`, `"carbon"`,
`"cost"`, `"trust"`, `"epc"` and `"all"`. The energy view and the exports have one
column per energy carrier. `results.filter(building=..., package=...)`
narrows the rows. `results.to_dataframe()` returns every column as a pandas
DataFrame, and `results.export(path)` writes `.csv`, `.xlsx` or `.json`. The
Excel file has a sheet that explains each column and one with the settings.
`results.plot("carbon" | "cost" | "energy" | "epc")` returns a Matplotlib figure with
one panel per building, or one panel for all in the `"epc"` plot. The cost plot stacks the present value of investment, energy
and replacements, shows residual value below zero and marks the global cost.

The first row of each building is the baseline. Climate impact and global cost
on a package row cover the whole period for the pathway up to that stage, so the
last stage of a staged package is the one to compare with other packages.
Savings and paybacks compare with the baseline.

`cost_payback_years` is the year in which the discounted energy cost savings have
repaid the investment. It is blank when that does not happen within the period,
and when the package does not lower the energy cost at all. That is common for
envelope work on its own: on the sample's 1970s house the envelope package costs
about 589,000 SEK and saves about 3,600 SEK a year, so it never repays, while
the heat pump package costs about 78,000 SEK, saves about 6,300 SEK a year and
repays in 16 years. A blank payback is a result, not a gap: the `coverage`
column says whether anything is missing. Compare `global_cost` with the baseline
to see how far a package is from paying for itself.

Every row also says how far it can be trusted, and names its known limits in the
`limits` column and under each table. See [How far can I trust this?](trust.md).
