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
[How the climate and cost numbers were checked](lca-verification.md) shows that the
carbon and cost columns equal an independent recomputation.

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
assumption, a fallback or a proxy, and says where a result shows each one.
"Row" means the `assumptions` column, "Limit" the `limits` column, "Missing" the
`missing` column, "Settings" the result's `settings` (the export's settings sheet),
and "Page" means this page only.

### Measured effects

`scripts/assumption_sensitivity.py` changes one assumption at a time and reruns RC
for three archetype buildings in Gothenburg weather (a 1975 house, a 1955 block and
a 1990 block), each with the Envelope, Windows and FTX, and Heat pump packages over
2027–2056. The ranges are the change against the reference run across buildings
(energy, baseline) and across buildings and packages (carbon and cost). In none of
the 25 changes did the package with the lowest global cost change for any
building. Rerun the script after a change to Data or the engines.

**Large** (more than 10 % on at least one result):

| Assumption | Alternative | Energy per m² | Carbon total | Global cost | Shown in |
| --- | --- | --- | --- | --- | --- |
| Ventilation system from the era default | FTX instead of the default | −27 to −18 % | −25 to −6 % | −12 to −5 % | Row |
| FTX heat recovery for units before 2022 | 0.80 instead of 0.60–0.75 | up to −15 % | up to −13 % | up to −7 % | Row |
| Heat pump seasonal COP (Data's field average) | COP × 0.8 / × 1.2 | +25 / −17 % | up to +13 / −8 % | up to +18 / −12 % | Row |
| Fuel boiler efficiency | 0.75 / 0.95 | +20 / −5 % | (no fuel factor) | up to +14 / −4 % | Row |
| Sveby occupant solar shading (0.71 houses, 1.0 multi-family) | the other value | up to ±12 % | up to ±10 % | up to ±9 % | Row |
| Climate factors held constant (Boverket) | Energimyndigheten scenarios | – | −38 to −13 % | – | Settings |
| Energy prices held constant | × 0.75 / × 1.25 | – | – | −24 to −7 % / +7 to +24 % | Settings; price year in Row |
| Discount rate 3 % real | 0 % / 5 % | – | – | +4 to +52 % / −22 to −3 % | Settings |
| Cost model not calibrated | all prices ±30 % | – | – | ±8 to 14 % (baseline), ±16 to 24 % (packages) | Limit `uncalibrated costs` |

**Medium** (2 to 10 %):

| Assumption | Alternative | Energy per m² | Carbon total | Global cost | Shown in |
| --- | --- | --- | --- | --- | --- |
| Atemp as 88 % of the outline floor area | 80 % / 95 % | +4 to +6 % / −4 to −3 % | −5 to −2 % / +2 to +4 % | −4 to −2 % / +1 to +3 % | Row |
| Window share of the facade (archetype or EPSM assumption) | ±0.05 | −2 to +3 % | −8 to +8 % | −9 to +9 % (window prices scale with area) | Row |
| Design outdoor temperature from the weather file (−11.9 °C) | −8 / −16 °C | – | up to ∓4 % (heat pump package) | up to ∓3 % | Row |
| Ventilation F where the default is S | F | 0 to +2 % | −4 to +3 % | 0 to +3 % | Row |

**Small** (under 1 % here):

| Assumption | Alternative | Energy per m² | Carbon total | Global cost | Shown in |
| --- | --- | --- | --- | --- | --- |
| Fan power at Boverket's advised ceiling | × 0.7 / × 1.3 | ±1 % | ±1 % | ±1 % | Row |

The fuel rows have no carbon total because Data has no constant climate factor for
fuel; pass one with `factors=`.

### Not yet measured

These are EPSM's estimates from how each value enters the calculation, or come
from other checks:

| Assumption | Shown in | Effect |
| --- | --- | --- |
| Constructions of the archetype's existing state; no renovations since construction | Row | A building renovated since it was built uses less than its archetype; the catalogue's cohort checks give the spread ([validation](validation.md#buildings-the-archetype-catalogue)) |
| RC instead of EnergyPlus | Row (engine and policies) | Homes: within 1 % before renovation, up to 7 % lower after. Schools: a wider spread, lower on well-insulated ones ([Engines](#engines)) |
| One-year EnergyPlus run with Kiva ground | Limit `one-year Kiva ground` | EnergyPlus heating 0 to 7 % high, 3 % on average |
| Existing equipment counted from the construction year and replaced on schedule | Row | B4 carbon and replacement cost of the baseline and of every package |
| Service lives with no public table: ventilation units, sealing, PV, basement insulation | Page | How often B4 replacements happen within the period |
| Heat pump unit at 15 kg per kW, assessed as galvanised steel | Limit `proxy climate factors` | Production impact (A1-A5) of heat pump measures |
| Heat-generator prices from the Danish Energy Agency, converted to SEK | Row | Replacement cost of existing heat generators |
| FTX duct layout (terminal density, duct lengths, unit size) | Page; the unpriced part is in Missing | FTX material quantities; ducts and terminals have no public price, so FTX cost is incomplete |
| Unknown non-residential use run with the generic screening profile | Row (operation from the archetype) | Internal gains and schedules, so heating, for buildings whose use is not resolved |
| Ground: RC's 0.3 m wall at grade in ISO 13370; Core's default Kiva foundation | Row | Under 0.2 % on the 1990 block for 0.2 or 0.4 m |
| Carbon payback counts each replacement in its year, less what the baseline would have replaced by then | Page | `carbon_payback_years` only. A package that renews a part the baseline had to replace soon is repaid early; one whose own work is renewed within the period is repaid late or not at all. New windows on the sample's 1950s block: 8.0 years, against a simple payback of 28.2 years, because the old windows were due in 2035 anyway. The rule follows EN 15978 (B4) and the "anyway renovation" of IEA EBC Annex 56; [worked example](lca-verification.md#carbon-payback-now-counts-replacements) |
| New windows are counted as the window product only; casing, sills, insulation and sealant around them are not | Page | Production and replacement impact of new windows. In a published Luleå case these extras add 28 % to the windows' own production carbon |
| Facade insulation rendered with 20 mm lime-cement render; steel mesh and fixings not counted | Page | Production and replacement impact of exterior wall insulation; about 40 % of that measure's A1-A5 |
| Removal by hand (C1 = 0) and 50 km to waste handling (C2) | Page | End-of-life C1 and C2, a small share of the C modules |
| End-of-life proxies: wood-aluminium window for all-wood windows, cellulose for wood fibre insulation | Page | C3 and C4 of those materials |
| Glazed share 0.75 of a window's area for its mass | Page | Window production impact |
| Air handling unit and existing heat generators assessed as galvanised steel at assumed kg per kW | Limit `proxy climate factors` | Production and end-of-life impact of those units |
| Public fallback factors for loose glass wool and low-flow fittings | Limit `fallback climate factors` | Until you fetch the EPD values |
| Low-flow fittings price escalated by an assumed 45 % from 2009 | Page | Investment for that one measure |
| Airtightness reached by window and wall work at no extra product or cost | Page | Sealing measure's impact and cost |
| Removal of an old heat generator or ventilation unit priced from assumed hours | Row | Removal labour cost |
| Window frames give no solar gain | Page | Solar gain through windows |
| Measures without a public example price (roof boards, interior and basement insulation, brick facing) priced from Data's cost model, where the kind of work has a fitted factor | Row | Investment and replacement cost of those measures. The roof boards' factor is the one fitted on exterior insulation, and a new roof membrane is not in the price |
| Ventilation units sized for homes (280 kg per 300 l/s) and ducts on a layout for homes, also in schools and offices | Page | Production and replacement impact of new ventilation; a half to a third of CO2data's default for schools and offices |
| Energy in a row is space heating and fans; hot water, lighting and equipment are left out | Row (`energy_boundary`) | Operating carbon and energy cost totals; savings are not affected |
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

These figures come from homes. For schools the spread between the engines is
wider, and it grows the better insulated the building is, mostly once heat
recovery is added. On a well-insulated school RC can come out well below
EnergyPlus, so use RC to compare and screen packages and confirm the final
choice with EnergyPlus (`engine="energyplus"`). The cause is being studied in
[epsm_rc#228](https://github.com/SB-Chalmers/epsm_rc/issues/228).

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
run in `results.directory` (the `directory` you gave, or a temporary folder), so a row can be traced back to its engine
output. The export's settings sheet records the engine, period, factors, prices
and package versions for the whole result.
