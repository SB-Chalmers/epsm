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
- The ventilation system and its heat recovery. Without an observed system, a
  building gets its archetype era's most common system (Boverket's BETSI survey
  for homes built up to 2005, an EPSM assumption for premises and from 2006). An
  FTX system's heat recovery is 0.8 for new units and 0.6 in use from 2022, both
  sourced, and 0.6 or 0.75 for older units, an EPSM assumption.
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

## Every assumption, by how much it moves results

This list collects the values that EPSM Data, Core, RC and LCA mark as an
assumption, a fallback or a proxy, and says where a result shows each one. The
size is how much a reasonable alternative value changes the number it feeds:

- **Large**: more than 10 %, or enough to change which package ranks first.
- **Medium**: about 2 to 10 %.
- **Small**: under 2 %, or only one module of one measure.

Sizes marked *measured* come from RC runs on the sample multi-family block (built
1990, Gothenburg weather). The others are EPSM's estimate from how the value enters
the calculation. "Row" means the `assumptions` column, "Limit" the `limits` column,
"Missing" the `missing` column, "Settings" the result's `settings` (the export's
settings sheet), and "Page" means this page only.

### Large

| Assumption | Shown in | Effect |
| --- | --- | --- |
| Ventilation system from the era default when none is observed | Row | *Measured*: the block uses 67 kWh/m² with F and 49 with FTX at 0.6. Pass `ventilation=` when you know the system |
| FTX heat recovery 0.6 or 0.75 for units before 2022 | Row | *Measured*: 0.60 → 0.75 lowers delivered energy by 11 %, 0.80 by 15 % |
| Atemp as 88 % of the outline floor area | Row | Every per-m² value scales with it. 80 % or 95 % moves kWh/m² by about ±9 %; totals do not change |
| Heat pump seasonal COP (Data's field average) and fuel boiler efficiency | Row | Delivered energy for heating scales with 1 / COP or 1 / efficiency |
| Constructions of the archetype's existing state; no renovations since construction | Row | A building renovated since it was built uses less than its archetype. The catalogue's cohort checks give the spread ([validation](validation.md#buildings-the-archetype-catalogue)) |
| Cost model not calibrated (prices, hours and plant as rounded assumptions, factors 1.0) | Limit `uncalibrated costs` | Investment and replacement costs can be off by tens of percent; compare packages, do not read quotes |
| Discount rate 3 % real for present values | Settings | Global cost and cost payback; a higher rate favours cheap packages |
| Climate factors and energy prices, held constant over the period unless you pass a scenario | Settings; the price year in Row | B6 carbon and energy cost scale with them; dated scenarios are in Data |

### Medium

| Assumption | Shown in | Effect |
| --- | --- | --- |
| Fan power at Boverket's advised ceiling, not measured | Row | Fan electricity is about 3 % of the F block's delivered energy and more with FTX; real fans can be higher or lower |
| Sveby occupant solar shading (0.71 for houses, 1.0 for multi-family after calibration) | Row | Heating changes by a few percent; the multi-family value was confirmed on 2,920 held-out buildings |
| One-year EnergyPlus run with Kiva ground | Limit `one-year Kiva ground` | EnergyPlus heating 0 to 7 % high, 3 % on average |
| RC instead of EnergyPlus | Row (engine and policies) | Within 1 % before renovation, up to 7 % lower after ([Engines](#engines)) |
| Design outdoor temperature from the weather file instead of the site's DVUT | Row | Sizes heat pumps and the existing heat generator, so their production impact and price |
| Service lives with no public table: ventilation units, sealing, PV, basement insulation | Page | How often B4 replacements happen within the period |
| Existing equipment counted from the construction year and replaced on schedule | Row | B4 carbon and replacement cost of the baseline and of every package |
| Heat pump unit at 15 kg per kW, assessed as galvanised steel | Limit `proxy climate factors` | Production impact (A1-A5) of heat pump measures |
| Heat-generator prices from the Danish Energy Agency, converted to SEK | Row | Replacement cost of existing heat generators |
| FTX duct layout (terminal density, duct lengths, unit size) | Page; the unpriced part is in Missing | FTX material quantities; ducts and terminals have no public price, so FTX cost is incomplete |
| Office and school window shares, and the orientation split for every type | Row | Heating and solar gain; on the block, ±0.05 window share moves delivered energy by under 1 % (*measured*), more in glazed offices |
| Unknown non-residential use run with the generic screening profile | Row (operation from the archetype) | Internal gains and schedules, so heating, for buildings whose use is not resolved |

### Small

| Assumption | Shown in | Effect |
| --- | --- | --- |
| Ground: RC's 0.3 m wall at grade in ISO 13370; Core's default Kiva foundation | Row | *Measured*: 0.2 or 0.4 m changes the block's delivered energy by under 0.2 % |
| Removal by hand (C1 = 0) and 50 km to waste handling (C2) | Page | End-of-life C1 and C2, a small share of the C modules |
| End-of-life proxies: wood-aluminium window for all-wood windows, cellulose for wood fibre insulation | Page | C3 and C4 of those materials |
| Glazed share 0.75 of a window's area for its mass | Page | Window production impact |
| Air handling unit and existing heat generators assessed as galvanised steel at assumed kg per kW | Limit `proxy climate factors` | Production and end-of-life impact of those units |
| Public fallback factors for loose glass wool and low-flow fittings | Limit `fallback climate factors` | Until you fetch the EPD values |
| Low-flow fittings price escalated by an assumed 45 % from 2009 | Page | Investment for that one measure |
| Airtightness reached by window and wall work at no extra product or cost | Page | Sealing measure's impact and cost |
| Removal of an old heat generator or ventilation unit priced from assumed hours | Row | Removal labour cost |
| Window frames give no solar gain | Page | Solar gain through windows |
| Hot water heated by the space-heating system in the energy class | Class `assumptions` | The energy performance number and possibly the class |

A value you can pass yourself (ventilation, Atemp, heating, factors, prices,
discount rate, your own catalogue or prices) replaces the assumption, and the row
then says what you gave.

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
