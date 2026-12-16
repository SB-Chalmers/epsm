# How the climate and cost numbers were checked

`evaluate()` takes its climate impact (LCA) and life-cycle cost (LCC) from
`epsm_lca`. This page describes a check of those numbers that shares no code with
`epsm_lca`, what it found and what it cannot show. It is a record from December
2026 on the development line; the test named below keeps it current.

## In short

| Check | Against | Result |
| --- | --- | --- |
| Every carbon and cost column of `evaluate()` | A separate recomputation from Data's raw source files | Equal to rounding on the three sample buildings and three packages |
| Boverket's A4 and A5.1 factors | Boverket's own transport legs and waste factors | Reproduced for all 203 resources, within the rounding of the published values |
| Production and end-of-life modules | LCAx, an open LCA calculation engine | Equal per module |
| End of life, biogenic carbon, module D | A hand calculation on the sample house | Equal |
| The facade insulation inventory | Its own price and service-life source | A gap: the render was missing. Fixed in Data |

## The recomputation

`tests/lca_ledger.py` reads the raw files that Data ships: Boverket's climate
database, the end-of-life table, the renovation catalogue, the service lives and
the carrier scenarios. It applies the formulas of EN 15978 and EN 15459 to them
directly:

- A1–A3, A4 and A5.1: installed quantity × factor.
- C1–C4: removed quantity × factor.
- B4: the part's A and C modules for each replacement, at installation + life,
  + 2 × life and so on, while the part is in the building and the period runs.
- B6: for each year, the delivered kWh of the state in use × that year's factor.
- Present value: amount ÷ (1 + r)^t, with energy paid at the end of each year.
- Residual value: price × remaining life ÷ life, discounted from the end of the
  period.

`tests/test_lca_independent_check.py` runs `evaluate()` with the RC engine for a
window swap, the `envelope` package and a staged package (envelope in 2027, heat
pump in 2035) over 2027–2076, and compares each row with the recomputation:
materials, removal, replacements, operation, total, saving, carbon payback,
investment, the present values, residual value and global cost. It does so with
constant climate factors and with a yearly scenario. Run it on the published
sample with:

```sh
EPSM_SAMPLE=epsm-sample-gothenburg-2026.12.zip python -m pytest tests/test_lca_independent_check.py
```

On the sample, the largest relative difference in any column was 4 × 10⁻¹⁵. The
carbon payback, which the recomputation finds by stepping through time, agreed
within 0.001 years.

The recomputation takes three things as given: the quantities Core records for
each step, the energy the engine calculates for each state, and the unit prices.
It checks the assessment, not those inputs.

## One row by hand

The window swap on the sample's single-family house can be followed with a
calculator. Core records 22.384 m² of new windows. Boverket's wood-aluminium
window (resource 6000000104) weighs 38.2 kg per m².

| Part | Calculation | kg CO2e |
| --- | --- | --- |
| A1–A3 | 22.384 m² × 38.2 kg/m² × 2.5 | 2 137.7 |
| A4 | 22.384 × 38.2 × 0.0539 | 46.1 |
| A5.1 | 22.384 × 38.2 × 0 | 0.0 |
| C2, old windows | 22.384 × 38.2 × 0.00899 | 7.7 |
| C3, old windows | 22.384 × 38.2 × 0.018 | 15.4 |
| B4, new windows once, in 2067 | 2 137.7 + 46.1 + 7.7 + 15.4 | 2 206.8 |
| B4, district-heating substation in 2050 and 2075 | 2 × 37.3 | 74.6 |
| B6 | 15 795.8 kWh × 0.056 × 50 years | 44 228.2 |
| Total | | 48 716.5 |

`evaluate()` reports 48 716.5 kg CO2e for this row. The baseline is 50 532.2, so
the saving is 1 815.7 kg CO2e, and the carbon payback is 2 206.8 ÷ ((48 250.7 −
44 228.2) ÷ 50) = 27.4 years.

## Factors against their source

Boverket publishes, for each resource, the transport legs behind its A4 value and
the waste factor behind A5.1. The test recomputes both for every resource in the
bundled database: A4 as distance × energy use per tonne-km × the fuel's factor,
and A5.1 as the waste share of A1–A3 (conservative) plus A4. All 203 resources
with an A4 value agree with the published figures to their three significant
digits.

Boverket's interface for fetching the database again was not reachable from where
this check ran, so the bundled file (version 02.07.000) was not compared with a
fresh download.

## Another tool

[LCAx](https://github.com/ocni-dtu/lcax) is an open calculation engine from DTU.
The envelope package of the sample house, entered as LCAx products with the same
factors, gives the same A1–A3, A4, A5, C2, C3 and C4. LCAx does not schedule
replacements itself, so B4 was checked against the EN 15978 formula only.

## What the check found

The arithmetic had no error. One gap was in the inventory: the facade
insulation candidates installed only the insulation board, while their price and
service life are those of a rendered facade
([epsm_data#200](https://github.com/SB-Chalmers/epsm_data/issues/200)). Data now
adds a 20 mm lime-cement render. On the sample buildings this changed the
`envelope` package as follows (2027–2076, constant factors):

| Building | Total before | Total after | Saving before | Saving after | Carbon payback |
| --- | --- | --- | --- | --- | --- |
| Single-family house, 1970s | 47.3 t | 49.3 t | 3.2 t | 1.2 t | 21.9 → 27.6 years |
| Multi-family block, 1950s | 722 t | 749 t | 203 t | 177 t | 13.3 → 16.0 years |
| Multi-family block, 1970 | 1 284 t | 1 343 t | 222 t | 163 t | 17.2 → 20.8 years |

Totals rise by 4 to 5 %. Savings fall more, because the render is counted when
it is installed and again when the facade is renewed after 40 years. Investment
is unchanged: the cost model already priced the render.

## What the check cannot show

- Whether the factors are right for the product that is installed. Boverket's
  values are generic, and the conservative column (typical × 1.25) is used.
- Whether the quantities and the energy are right. See
  [How the results were checked](validation.md) for the energy engines.
- A comparison with a published renovation case study. None with a full
  inventory could be reached for this check.
- Choices of method. The recomputation follows the same rules as `epsm_lca`:
  existing parts are taken to have been replaced on schedule since construction,
  a replacement two years before the period ends counts in full for carbon, and
  carbon payback leaves replacements out. [How far can I trust this?](trust.md)
  lists these.
