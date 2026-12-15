# How far can I trust this?

Every row of an `evaluate()` result carries three kinds of information about
itself: what it covers, what was assumed and which inputs produced it. Read them
with `results.table("trust")`, or in the export.

## Status

| Status | Meaning |
| --- | --- |
| `complete` | Energy, climate impact and cost are all calculated from stated inputs |
| `incomplete` | At least one part could not be calculated. The other parts are valid |
| `not applicable` | No measure of the package fits this building |
| `not ready` | The building lacks inputs the engine needs. `missing` lists them |
| `failed` | The energy run stopped. `missing` holds the reason |

A missing value is shown as a dash and stored as empty, never as zero. A total
is given only when every part of it is known. For example, when the removed
windows have no waste-treatment factor, the row keeps its operational impact
(`carbon_b6_kgco2e`) but has no `carbon_total_kgco2e`.

## Coverage

Each part of a row is `covered`, `incomplete` or `excluded`:

| Column | Part |
| --- | --- |
| `coverage_energy` | Annual delivered energy from the engine |
| `coverage_carbon_a1_a5` | Production, transport and installation of the work |
| `coverage_carbon_b4` | Replacements within the period |
| `coverage_carbon_b6` | Operational energy over the period |
| `coverage_carbon_c` | Removal and waste treatment of what the work took out |
| `coverage_investment` | Cost of the work |
| `coverage_energy_cost` | Cost of delivered energy |
| `coverage_replacement_cost` | Cost of replacements within the period |

`excluded` means you chose not to count the part, for example with
`replacements=False`. `incomplete` means a needed input is missing, and the
`missing` column names it: the product and factor, the measure without a cost
estimate, or the carrier without a price.

With the public catalogue, most standard packages are complete. Some measures
are priced only in part, such as FTX, where the air handling unit has a public
price but the ducts and terminals do not; those rows have no cost total. The
heat pump unit's production impact is a proxy value per kW, named in the
catalogue. Values from EPD International are not shipped with Data. Two
measures that rely on them, loose glass wool in the attic and the low-flow fittings
of `reduce_dhw.low_flow_fittings`, use a public fallback factor until you fetch the
EPD values to your machine with `epsm-catalogue --epd-fetch all` (see "Sources" in
the epsm_data documentation). Their rows are complete and carry the limit
`fallback climate factors` until then. Supply your own catalogue with
`evaluate(..., renovations=...)`, or limit what is counted with `assessment={...}`; the row then states the narrower
scope.

## Known limits

A row can be complete and still have a documented weakness. The `limits` column
names the ones that apply, and `results.table()` lists them under the table:

| Limit | Meaning |
|---|---|
| `uncalibrated costs` | Investment and replacement costs come from public example prices and a cost model whose calibration factors are still 1.0. Compare packages with them; do not read them as quotes |
| `one-year Kiva ground` | EnergyPlus heating is about 3 % above its settled value on average (0 to 7 %), because the Kiva ground has not settled in a one-year run. RC rows do not carry it |
| `fallback climate factors` | A product's EPD values are not on this machine, so Data's public fallback value is used (Boverket's generic glass wool, CO2data's generic faucets). It goes away after `epsm-catalogue --epd-fetch all` |
| `proxy climate factors` | Part of the material or replacement impact uses a proxy factor, such as the heat pump unit's value per kW |

`results.limits` gives the same texts as a dictionary. The evidence for each is in
[How the results were checked](validation.md).

## Assumptions

The `assumptions` column lists what was assumed for the row:

- Building inputs the source did not state, such as Atemp taken as 88 % of the
  gross floor area, the storey height, the archetype's window share and the
  heating supply.
- The fan power of mechanical ventilation. It is Boverket's advised ceiling for
  new systems (BBR section 9:6, general advice): 0.6, 1.5 and 2.0 W per l/s for
  F, FT and FTX fans from before 2021, and 0.5, 1.1 and 1.5 from 2021 and for
  fans a renovation installs. Measured fan power can differ.
- The engine and its modelling choices, such as the RC ground and airflow
  policies.
- The design outdoor temperature used to size heat pumps and the existing heat
  generator, when it was derived from the weather file.
- Existing equipment that could not be recorded, with the reason. `evaluate()`
  gives each building the heat generator its heating carrier implies (a
  district-heating substation, a boiler, an electric heater or a heat pump),
  sized from the design heat load, and the exhaust fan or air handling unit its
  ventilation system implies. A heat-pump or ventilation stage then counts what
  it takes out in the end-of-life column. A fuel boiler is taken as an oil boiler.
  Taking the old unit out is priced as labour from Data's cost model, with
  assumed hours.
- Replacement of what the building keeps. Existing windows, the heat generator
  and the ventilation unit are bought again, like for like, each time their
  service life ends (Data's service lives: 40 years for windows, 25 for a
  district-heating substation or ventilation unit, 20 for a boiler or heat
  pump). Their age is counted from the construction year, and a part older than
  its life is taken to have been replaced on schedule. This is why a baseline has
  replacement carbon (B4) and a replacement cost. Equipment prices come from
  Data's cost model, where heat generators use Danish Energy Agency figures
  converted to SEK; windows use the catalogue price of `replace_window.u_1_22`.
  Walls, roofs and floors are not replaced. A building without a construction
  year gets no such replacements, and its rows say so.
- Hot water in the Boverket energy class. `EnergyResult.energy_class` counts hot
  water as heated by the same system and carrier as space heating (district
  heating, fuel or electricity), at that system's efficiency. A building with a
  separate electric water heater, or hot water from another carrier, would get a
  different energy performance number and possibly another class. The class result
  lists this under `assumptions`.
- How factors and prices were supplied and that they were held constant.

Buildings made from footprints and archetypes are typical buildings of their
type and age. Use their results to compare packages and to learn the workflow.
Do not read them as predictions for the real address.

## Engines

Both engines calculate space heating and fan electricity for the same building
description. RC is fast and suits comparisons across many buildings and
packages. EnergyPlus is the detailed reference. On the sample buildings, RC's
delivered energy is within 1 % of EnergyPlus before renovation. After
renovation RC comes out up to 7 % lower, most after envelope insulation on the
multifamily blocks. Both engines rank the packages in the same order. To see
the difference for your buildings, run both and compare.

EnergyPlus here means version 24.2.0 in its official re-release (tag v24.2.0a,
build 94a887817b), which fixes two bugs in the original 24.2.0. Every EPSM
package and Studio's workers are tested with that build; `energyplus --version`
shows which one you have. The sample buildings give the same delivered energy on
both builds.
[How the results were checked](validation.md) collects the evidence behind
both engines, the weather, the archetypes and the costs.

## Provenance

`provenance_id` identifies the inputs of a row: the building states, the energy
runs, the assessment settings and the package versions. Two rows with the same
ID were calculated from the same inputs. `evaluation_id` names the saved energy
run in the `directory` you gave, so a row can be traced back to its engine
output. The export's settings sheet records the engine, period, factors, prices
and package versions for the whole result.
