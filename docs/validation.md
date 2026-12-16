# How the results were checked

An EPSM result is only as good as its weakest input. This page lists what has
been checked, against what and with what result, and where that evidence stops.
[How far can I trust this?](trust.md) explains how to read the status, coverage
and assumptions on each result row. This page explains the evidence behind
those rows.

The state described here is the December 2026 development line. Each section
links to the page in its package that holds the figures and how to reproduce
them. Those pages are updated when the evidence changes. This summary may lag
behind them.

## In short

| Part | Checked against | Where it stands |
| --- | --- | --- |
| RC energy engine | EnergyPlus 24.2 on the same buildings | Within a few per cent on simple buildings. Close to EnergyPlus on catalogue stand-in buildings since the slab-edge ground. Ranks buildings and settings as EnergyPlus does |
| EnergyPlus | ASHRAE 140 fabric cases, through the RC benchmark | Meets 39 of 40 acceptance criteria. EnergyPlus is a reference, not the truth |
| Weather | Multi-year SMHI records and OneBuilding's TMYx | A Gothenburg typical year is within 1.5 % of the record's mean heating degree days |
| Archetype catalogue | Measured heating in energy performance certificates | A cohort test with stated targets. Fabric is never fitted to measured energy |
| Climate factors and service lives | Public sources, named per value | Sourced where a public table exists. The rest are marked as assumptions |
| Climate and cost arithmetic | A recomputation from the raw source files that shares no code with `epsm_lca` | Every carbon and cost column agrees to rounding on the sample ([details](lca-verification.md)) |
| Costs | Public example costs and an assumption-based cost model | Not yet calibrated against a price book. Use costs to compare packages, not as quotes |

## Energy: RC and EnergyPlus

EPSM runs the same building description through two engines. RC (`epsm_rc`)
is a reduced-order ISO 52016-1 model that takes seconds per building.
EnergyPlus is the detailed reference. RC's page
[Agreement with EnergyPlus](https://github.com/SB-Chalmers/epsm_rc/blob/dev/docs/energyplus-agreement.md)
holds the figures, the cases and the scripts that produce them. In summary:

- **Standard fabric tests.** RC meets all 40 ASHRAE 140-2020 acceptance
  criteria for the single-zone fabric cases, and EnergyPlus meets 39. CI runs
  this check on RC, so a change that breaks a criterion cannot be released.
- **Simple buildings.** On the building forms EPSM Studio offers, RC's annual
  heating is 0.97–1.01 × EnergyPlus, and every case is within ±20 %.
- **Catalogue buildings.** On 144 stand-in buildings assembled the way database
  records are, RC's annual heating is about 1.00 × EnergyPlus for single-family
  houses and 0.98 × for multifamily blocks (0.89 × for multifamily in the
  Advanced renovation state). Earlier runs on real Swedish stock,
  made before RC modelled the slab-edge ground loss, came out at 0.85 × and
  0.94 ×. Those real-stock runs have not yet been repeated.
- **Ranking.** Across buildings and input changes, RC orders results much as
  EnergyPlus does (Spearman 0.95–1.00 per input).
- **Ground.** RC applies ISO 13370's seasonal lag to ground loss
  ([epsm_rc#180](https://github.com/SB-Chalmers/epsm_rc/issues/180)). The
  reference itself is not settled: in a one-year run, EnergyPlus's Kiva ground
  has not reached a steady yearly cycle (see
  [What has not been checked](#what-has-not-been-checked)).

**What this means for you.** Use RC to screen, rank and compare many buildings
and packages. Confirm absolute levels and close decisions with EnergyPlus.
Switching engines is one argument: `evaluate(..., engine="energyplus")`. Both
comparisons are between models. Neither engine has been checked here against
metered energy of the individual building you study.

What both engines leave out: domestic hot water is not simulated, and cooling is
sensible only (RC has no latent load). Delivered energy covers space heating and
ventilation fans through one shared heating-delivery step, so the two engines
cannot differ there.

## Weather

Weather files are built from SMHI observations and STRÅNG solar radiation by
`smhi2epw`, which keeps a receipt of every source response next to each file.
The sample dataset uses one actual year (Göteborg A, 2023).

Typical years follow ISO 15927-4 (`smhi2epw.compile_tmy`). They were checked on
15 years of records (2009–2023) for Göteborg A
([smhi2epw#23](https://github.com/SB-Chalmers/smhi2epw/issues/23)):

- The typical year's heating degree days are 1.5 % below the record mean, and
  its global horizontal irradiation is 1.6 % below it.
- Single years range from 2525 to 3903 heating degree days, so a typical year
  hides a wide spread.
- OneBuilding's TMYx for the same station was 0.5 % above the mean of the years
  it overlaps with ours.

A typical year suits comparing packages. A specific year suits comparing with
measured energy. See the smhi2epw page
[Typical year](https://github.com/SB-Chalmers/smhi2epw/blob/dev/docs/typical_year.rst)
for the method.

## Buildings: the archetype catalogue

A building made from a footprint, or from a database record without a full
description, takes its constructions, windows, ventilation and operation from
the Data archetype for its type, construction era and climate zone. The
catalogue is tested against measured heating, not fitted to it. Data's page
[Measured-data validation](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/validation.md)
gives the full contract:

- Each archetype has three states: Existing, Standard and Advanced. A real
  building is **covered** when its measured heating lies between the Advanced
  and Existing results. It is **matched** when one state is within ±20 %.
- A cohort (type × era) passes when at most 15 % of its buildings lie above
  Existing, at most 15 % below Advanced, and at least half are matched. The
  ±20 % band is a working choice, not a standard.
- U-values and constructions come from sourced typologies (TABULA) and surveys
  (BETSI, STIL2). They are never adjusted to measured heating, because annual
  heating cannot tell transmission apart from airtightness, ventilation and
  behaviour, and a fitted U-value would overstate renovation savings.

So results for a footprint building describe a typical building of its type and
age. They are not a prediction for the real address. Each building's
`assumptions` lists what it took from the archetype.

Separately, installed-package checks build Data, Core and EPSM from wheels and
run the same archetype through RC and EnergyPlus on every release candidate
([installed archetype checks](archetype-installed-checks.md)). They show that the
packages connect correctly, not that the results are right.

## Inputs: sourced or assumed

Every value EPSM uses is either sourced (it names a public source) or an
assumption (it is marked as one). The result rows carry both kinds in their
`assumptions` column.

- **Constructions and windows.** Each value names its source and a provenance
  tier in Data: a published typology, a survey, or a survey that was calibrated
  ([Data catalogue](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/catalogue.md)).
- **Climate factors.** You pass these to `evaluate()`. The tutorial uses
  Boverket's climate-declaration values held constant, and Data also ships
  dated scenarios
  ([lifecycle inputs](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/lifecycle-inputs.md)).
  Material factors come from public datasets. EPD values are not shipped. A
  material whose factor is missing leaves its module incomplete, and nothing is
  filled in.
- **Service lives.** Envelope service lives come from BBSR (2017), and heat
  generators from the Danish Energy Agency technology data. Ventilation,
  sealing, PV and basement insulation have no public table yet, so their service
  lives are EPSM assumptions and say so.
- **Fan power and existing equipment.** Fan power is Boverket's advised ceiling
  for new systems, not a measurement. The existing heat generator and
  ventilation unit are inferred from the heating carrier and ventilation type.
- **Building inputs a source did not state.** Atemp at 88 % of the outline floor
  area, storey height, storey count and construction year are listed on each
  building when they were assumed.

## Costs

Investment for most measures comes from public example costs in the Data
renovation catalogue, moved to one price year with Data's construction cost
indices. Some measures have no public price, such as FTX ducts and terminals,
roof boards and basement insulation. Those rows show investment as incomplete
rather than guessing it.

Replacements of existing equipment, and its removal, are priced with Data's
cost-centre model
([existing equipment](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/renovation-catalogue.md#existing-equipment-removal-and-like-for-like-replacement)).
Heat-generator replacements follow the Danish Energy Agency's 2025 figures,
converted to SEK. They are Danish prices, not Swedish quotes. Removal is priced
from labour hours. The hours for a heat generator reproduce the Danish Energy
Agency's dismantling cost, and the per-kW part and the hours for ventilation
units are EPSM assumptions.

The model's labour rate comes from SCB pay statistics. Its material prices, hours
and plant are rounded assumptions, marked row by row. **The model is not yet
calibrated.** Each work type has a calibration factor, currently 1.0. A holder of
a Wikells Sektionsdata licence can fit the factors with
`tools/calibrate_cost_model.py`, which stores only the rounded factors, never the
licensed prices. Until that is done, read costs as consistent estimates for
comparing packages, not as quotes for a project. To use your own prices, pass an
overlay file
([using your own prices](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/renovation-catalogue.md#using-your-own-prices)).

Energy prices are yours to pass. Present values use a 3 % real discount rate by
default, as in the EU cost-optimal method.

## Coverage in results

Every result row says, part by part, whether it is `covered`, `incomplete` or
`excluded`, and names what is missing. A dash is an unknown value, never a zero,
and a total is shown only when all its parts are known. See
[How far can I trust this?](trust.md) for the columns and statuses.

## What has not been checked

- Results for an individual building against its own metered energy.
- Domestic hot water, latent cooling and heating systems beyond the shared
  delivery step.
- Costs against a price book (see [Costs](#costs)).
- Embodied carbon of a Swedish renovation against a published case, line by line. Operating
  carbon, totals, payback and material factors were compared with three
  published cases and two Swedish window studies (see
  [How the climate and cost numbers were checked](lca-verification.md)).
- The real-stock RC comparison since the slab-edge ground and the ground
  timing work in epsm_rc#180.
- EnergyPlus's ground start-up. Core runs EnergyPlus for one year, and Kiva's
  ground takes decades to settle from where EnergyPlus starts it. On eight
  reference houses, one-year heating is 0–7 % above the settled value (2.9 % on
  average). The gap is largest for big slabs in mild climates. RC's ground model
  was matched to the one-year runs. Whether to change the EnergyPlus set-up is
  open in [epsm_core#194](https://github.com/SB-Chalmers/epsm_core/issues/194).

When one of these is done, its section on this page and its package page will
say so.
