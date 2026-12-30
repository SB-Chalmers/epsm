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
| The bundled Boverket database | A fresh download from Boverket | Identical, version 02.07.000 |
| Operating carbon and carbon payback | A published study of four renovated Swedish multi-family buildings | Operating carbon within 1 %; the paper's payback counts replacements, and EPSM's now does too |
| Totals and carbon payback | A published office retrofit with every scenario tabulated | Operating carbon, totals and payback reproduced for all four retrofit scenarios |
| Window production carbon and window payback | Swedish product declarations and two Swedish studies | Inside the range of 14 declarations, 18 % above their mean; simple payback 26 to 28 years against 30 in the Umeå case |
| Material factors | A published house renovation with embodied carbon per measure | Within a factor of 1.7, higher for windows and lower for roof insulation and the heat pump |
| End of life, biogenic carbon, module D | A hand calculation on the sample house | Equal |
| Schools, preschools and an office | The same recomputation, a hand calculation and CO2data's defaults for ventilation equipment | Arithmetic equal. Roof insulation was not applied to flat roofs of buildings made from archetypes, offices from 1960 excepted (epsm_data#225, fixed). Ventilation equipment is a half to a third of the Finnish default |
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
the saving is 1 815.7 kg CO2e. The work itself costs 2 183.8 + 23.1 = 2 206.8 kg
CO2e and saves (48 250.7 − 44 228.2) ÷ 50 = 80.5 kg CO2e a year, so it is repaid
after 27.4 years. Carbon payback also counts replacements in their years, less
what the baseline would have replaced. Here the baseline renews its old windows
in 2055, year 28, and the package renews its new ones in 2067, year 40. By then
the savings cover both, so the payback stays 27.4 years.

## Factors against their source

Boverket publishes, for each resource, the transport legs behind its A4 value and
the waste factor behind A5.1. The test recomputes both for every resource in the
bundled database: A4 as distance × energy use per tonne-km × the fuel's factor,
and A5.1 as the waste share of A1–A3 (conservative) plus A4. All 203 resources
with an A4 value agree with the published figures to their three significant
digits.

The bundled file was also compared with a fresh download from Boverket's
interface on 16 December 2026. The two are identical: version 02.07.000,
published 21 January 2026, 230 resources.

## Another tool

[LCAx](https://github.com/ocni-dtu/lcax) is an open calculation engine from DTU.
The envelope package of the sample house, entered as LCAx products with the same
factors, gives the same A1–A3, A4, A5, C2, C3 and C4. LCAx does not schedule
replacements itself, so B4 was checked against the EN 15978 formula only.

## Published cases

### Four multi-family buildings in Borlänge

Khadra, Akander and Myhren (2024), *Greenhouse Gas Payback Time of Different HVAC
Systems in the Renovation of Nordic District-Heated Multifamily Buildings*,
Buildings 14(2), 413, [doi:10.3390/buildings14020413](https://doi.org/10.3390/buildings14020413),
follows four buildings from 1969 to 1971 in Borlänge, 3 879 m² heated floor area
each. All four got attic and wall insulation, new windows and a new heating
distribution system, and each got a different ventilation system. The study uses
measured energy, One Click LCA with product declarations, a 50-year period, and
the same carrier factors as `evaluate()`'s defaults: 56 g CO2e/kWh for district
heating and 37 g CO2e/kWh for electricity.

The paper gives its energy use and results in figures, so the values below were
read off the charts and carry about ±2 % reading error. The comparison is a hand
calculation with EPSM's rules. It does not run a building model.

| Renovation | Energy after, district heating + electricity (kWh/m², year) | Operating carbon over 50 years (kg CO2e/m²): EPSM's rule / paper | Payback in years: without replacements / with replacements / paper |
| --- | --- | --- | --- |
| Exhaust ventilation | 124 + 5.5 | 357 / 357 | 16.5 / 20.6 / 17 to 18 |
| Heat recovery ventilation | 100 + 9 | 297 / 298 | 12.0 / 19.6 / 17 to 18 |
| Exhaust air heat pump | 41 + 24.5 | 160 / 160 | 5.3 / 7.6 / 7 |
| Exhaust air heat pump and solar panels | 70 + 8 | 211 / 212 | 7.6 / 11.4 / 11 |

Before the renovation the buildings used 154 + 6 kWh/m².

What this shows:

- **Operating carbon agrees.** Energy use × carrier factor × 50 years gives the
  paper's B6 bars to within the reading error.
- **The payback rule differed, and it mattered.** The paper divides all embodied
  carbon, replacements included, by the yearly saving. When this comparison was
  made, `evaluate()`'s carbon payback left replacements out. With the paper's
  own embodied figures the paper's rule gives 7.6 and 11.4 years for the two
  heat-pump buildings, against 7 and 11 in the paper, and the old EPSM rule gave
  5.3 and 7.6 years. Equipment with a 20-year life is replaced twice in 50
  years, so the old payback was 20 to 40 % shorter on equipment-heavy packages.
  Carbon payback now counts replacements; see the next section. The totals were
  never affected: they include B4.
- **The paper is not fully consistent with itself for the first two buildings.**
  Its cumulative chart ends the unrenovated line about 5 % above what its energy
  chart gives, which is why 20.6 and 19.6 years here stand against 17 to 18 there.
- **Embodied carbon can only be compared in order of magnitude.** The paper
  reports 28 to 36 kg CO2e/m² for A1–A3 and does not publish its product
  factors. The parts of its inventory that Boverket's database covers
  (insulation, plasterboard, brick facing, radiators as steel, and windows at an
  assumed 1.5 m² each) come to 13 kg CO2e/m² with Boverket's typical values and
  17 with the conservative ones. The rest is equipment that Boverket has no
  record for: the district heating substation, pipes, ducts, fans, the air
  handling unit and the heat pump.

### An office retrofit with every scenario tabulated

Bassorizzi, Maltese, Bolognesi, Branca and Guante Henriquez (2026), *Operational
Decision Support via BIM-Integrated LCA Workflows*, Buildings 16(20), 3980,
[doi:10.3390/buildings16203980](https://doi.org/10.3390/buildings16203980),
compares envelope retrofits of a 2 093 m² office in Lugano over 60 years. It is
not a Swedish house, but it is the only case found that tabulates everything a
recalculation needs: energy demand per scenario, the carrier factors (gas 0.230
and electricity 0.125 kg CO2e/kWh), the carbon spent in year 0, the later
replacements, the totals and the payback. The numbers below come from its
tables, with no chart reading. Operating carbon is demand × factor × area × 60
years, and payback is `epsm_lca`'s own payback function on the paper's inputs.

| Scenario | Operating carbon, recalculated / paper (kg CO2e) | Total, recalculated / paper (kg CO2e) | Payback, recalculated / paper (years) |
| --- | --- | --- | --- |
| Wall insulation | 3 694 852 / 3 694 852 | 4 372 365 / 4 372 366 | 5.68 / 6 |
| Windows | 4 621 413 / 4 621 413 | 5 152 070 / 5 152 071 | 9.43 / 10 |
| Wall insulation and windows | 3 546 109 / 3 546 109 | 4 265 601 / 4 265 601 | 6.03 / 7 |
| Walls, windows and roof | 3 089 438 / 3 089 438 | 3 846 196 / 3 846 195 | 5.50 / 6 |

The paper reports payback in whole years, rounded up, so every row agrees. Its
payback looks at the carbon spent in year 0 and notes that the later
replacements fall after the crossing. `epsm_lca`'s rule, which also counts those
replacements in their years, gives the same paybacks here because the savings by
then are several times larger than the replacements.

### A house renovation with an inventory per measure

Seddiki and Bennadji (2025), *A Life Cycle Carbon Assessment and Multi-Criteria
Decision-Making Framework for Building Renovation Within the Circular Economy
Context: A Case Study*, Buildings 15(11), 1894,
[doi:10.3390/buildings15111894](https://doi.org/10.3390/buildings15111894),
lists quantities, service lives and embodied carbon over 60 years for each
measure on a 148 m² house from 1930 in Groningen, calculated with One Click LCA.
It leaves out transport to site. This allows a comparison of factors, measure by
measure, with what EPSM takes from Boverket:

| Measure in the paper | Paper | Boverket typical | Boverket conservative, as EPSM uses |
| --- | --- | --- | --- |
| Triple-glazed wooden windows, 28.6 m², 40-year life, kg CO2e per m² of window over 60 years | 118 | 153 | 191 |
| Roof: 140 mm stone wool on 51 m² and 12.5 mm plasterboard on 62 m², kg CO2e | 698 | 390 | 488 |
| Air-to-water heat pump, 10 kW, 22-year life, kg CO2e per kW and unit | 337 | | 255 (EPSM's proxy) |

The Boverket columns are A1–A3 only, with the window bought twice in 60 years
as EPSM's replacement rule has it. The heat pump figure assumes the paper counts
three units in 60 years. EPSM is higher than the paper for windows and lower for
roof insulation and the heat pump, each within a factor of 1.7. That is the
spread to expect between generic data and product declarations, and it is why
the conservative column is used. It does not point to an error on either side.

### Swedish studies of window replacement

New windows are the one measure with several Swedish sources that state their
inputs. Two were used:

- Rosenkvist (2022), *Climate impact of energy retrofitting measures: an
  analysis of energy and carbon payback times for replacing windows*, degree
  project, University of Gävle. It collects A1–A3 values from 14 Swedish
  product declarations and reports the case of Nydahl et al. (2019), a
  residential building in Umeå on district heating.
- Sällström Eriksson and Lidelöw (2025), *Maintaining or replacing a building's
  windows: a comparative life cycle study*, International Journal of Building
  Pathology and Adaptation 43(4), 766–786. A 5 298 m² building in Luleå, with
  quantities and factors in its supplementary table.

Production of a triple-glazed window, A1–A3:

| Source | kg CO2e per m² of window | kg CO2e per kg of window |
| --- | --- | --- |
| EPSM: Boverket's wooden window, conservative | 95.5 | 2.5 |
| Boverket's wooden window, typical | 76.4 | 2.0 |
| 14 Swedish product declarations (Rosenkvist) | 62.1 to 106.9, mean 81.0 | |
| Nydahl et al. (2019), aluminium-clad wood, as reported by Rosenkvist | 110 | |
| Luleå case, wooden window declaration | | 1.4 |
| Luleå case, aluminium-clad (Boverket typical 2.3, conservative 2.88) | | 1.74 |
| Luleå case, PVC (Boverket typical 2.1, conservative 2.63) | | 2.4 |

EPSM's value is inside the range of the Swedish declarations and 18 % above
their mean. Boverket's typical value is 6 % below the mean. Product declarations
for a specific window can be 30 to 45 % lower than Boverket's generic value,
as in Luleå.

Carbon payback of new windows on district heating:

| Case | Production (kg CO2e per m² of window) | Heat saved (kWh per m² of window, year) | Heat factor (kg CO2e/kWh) | Simple payback (years) |
| --- | --- | --- | --- | --- |
| Nydahl et al. (2019), Umeå | 110 | 92 | 0.040 | 30 |
| Rosenkvist's formula, mean declaration, Swedish district heating mix | 81.0 | 92 | 0.0537 | 16 |
| EPSM, single-family house 1970s | 98.6 | 64 | 0.056 | 27.4 |
| EPSM, multi-family block 1950s | 98.6 | 62 | 0.056 | 28.2 |
| EPSM, multi-family block 1970 | 98.6 | 69 | 0.056 | 25.7 |

EPSM's production figure here includes transport and the removal of the old
windows. Rosenkvist's formula, production ÷ (heat saved × factor), gives EPSM's
simple payback when it is fed EPSM's numbers. EPSM's heat saving of 62 to 69 kWh
per m² of window is at the low end of the studies, which range from 70 to 145
for Stockholm (Karlsson and Roos 2004, cited by Rosenkvist) depending on how
poor the old window was. EPSM's simple paybacks of 26 to 28 years sit beside
Nydahl's 30. Rosenkvist finds 1.4 to 66 years across all her combinations for
the Swedish district heating mix, so a payback for windows is only as good as
the three inputs behind it. The reported `carbon_payback_years` can be shorter
than the simple payback, for the reason given under
[Carbon payback now counts replacements](#carbon-payback-now-counts-replacements).

The Luleå study concludes that new windows never repay their carbon there: 3.3
kWh per m² of floor area saved each year at 25 g CO2e/kWh is 4.8 kg CO2e/m² over
60 years (3.3 × 0.025 × 60 = 4.95 before the paper's rounding), against 7.3 to
43.8 for the windows. EPSM's rule gives the same answer on those numbers.

The Luleå inventory also shows a gap in EPSM's. Besides 15 193 kg of windows it
lists casing, sills, insulation and 469 kg of sealant, which add 28 % to the
production carbon of the windows themselves. EPSM counts the window product
only. [How far can I trust this?](trust.md) states this.

### Papers that could not be used

- Ramírez-Villegas, Eriksson and Olofsson (2019), Energies 12(3), 344, and
  (2020), Energies 13(1), 80: the same Borlänge building with a full inventory,
  but results only as charts and percentages, and no product factors.
- Farsäter, Wahlström and Johansson (2021), *Uncertainty analysis of climate
  change potential assessments of five building energy renovation measures in
  Sweden*, SN Applied Sciences 3, 863: results are quartile ranges per m² of
  floor area with production and operation combined, and the floor area is not
  given. Its window weight, 39.2 kg/m², matches Boverket's. It assumes a
  30-year life for windows where EPSM uses 40.
- Persson (2022), degree project, KTH: embodied against operational carbon of
  the envelope of a new building, not a renovation.
- Halawi (2024), degree project, KTH: a calculator for a district in Kista built
  on factors from other literature, with no case inventory of its own.

## Schools and offices

The sample buildings are homes. The same check was repeated on five made-up
buildings from Data's archetypes, built with `Portfolio.from_archetypes` on the
sample's Gothenburg weather and district heat: a one-storey school from 1965
(1,400 m²), a two-storey school from 1990 (2,112 m²), preschools from 1975 and
2005 (598 m² each) and a four-storey office from 1972 (2,376 m²). Each got wall
insulation, roof insulation, new windows, FTX ventilation and a heat pump on
their own, and the `envelope`, `windows_ftx` and `deep` packages, over 2027 to
2076. The runs include two fixes that were open when this was written: Core's
airflow fix (epsm_core#248) and Data's roof-board fix (epsm_data#225). Without the second,
no roof insulation is applied to a flat-roofed archetype building, and the
`envelope` and `deep` packages run without their roof step.

The separate recomputation gives the same carbon in every row, to the last
digit a float can hold. So the arithmetic holds for these buildings too. What
follows is about the quantities and the rules.

### The 1965 school by hand

The school is 70 by 22.7 m with one storey of 3.6 m, a quarter of the facade
is window, and its ventilation is exhaust only at 3 l/s per m².

| Measure | Quantity | Carbon to install (A1 to A5) | Per unit |
| --- | --- | --- | --- |
| Walls, 100 mm stone wool and render | 501 m² wall, 8 and 36 kg/m² | 11,900 kg CO2e | 24 kg CO2e per m² wall |
| Roof, 150 mm stone wool board | 1,591 m² roof, 19.5 kg/m² | 54,600 | 34 per m² roof |
| Windows, U 0.90 | 167 m² | 16,300 | 98 per m² window |
| Ventilation, new FTX system | 15 units of 280 kg, 1,440 kg of ducts, 94 terminals | 21,100 | 15 per m² floor |
| Heat pump, air to water | 208 kW | 53,800 | 258 per kW |

The energy follows from the same numbers. The exhaust fans use
4,200 l/s × 0.6 W per l/s × 2,200 hours = 5,545 kWh a year and the FTX fans
4,200 × 1.5 × 2,200 = 13,862 kWh, which is what the rows say. Operating carbon
of the baseline is 254,712 kWh of district heat × 0.056 plus 5,545 kWh of
electricity × 0.037, times 50 years: 723,450 kg CO2e.

The heat pump is sized for the whole design heat load, 149 W per m² here,
because the school ventilates at 3 l/s per m² without heat recovery. It is
replaced after 20 and 40 years, so three units are counted.

### Ventilation equipment against a Finnish default

CO2data, the Finnish national database, gives default values for building
services per m² of heated area. They come from Granlund's study of real Finnish
projects (report *Building service R01.03*), take the highest of five cases and
include a 20 % margin. They describe new buildings.

| | Air handling units | | Whole ventilation system | |
| --- | --- | --- | --- | --- |
| | kg per m² | kg CO2e per m² | kg per m² | kg CO2e per m² |
| CO2data, schools and daycare | 5.5 | 23 | 13.0 | 45 |
| EPSM, the 1965 school | 3.0 | 11 | 4.1 | 15 |
| CO2data, offices | 2.8 | 12 | 8.1 | 28 |
| EPSM, the 1972 office | 1.3 | 5 | units only | |

EPSM installs one 280 kg unit for every 300 l/s, a size meant for homes, and
its ducts follow a layout for homes. For schools and offices its ventilation
equipment is therefore about a half to a third of the Finnish default. In these
examples that does not move the ranking, because the heat a new system saves is
ten times its carbon, but it understates what the measure costs. CO2data
replaces units after 20 years and ducts after 50. EPSM replaces the whole
measure, ducts included, after 25. Sizing units for schools and offices is
epsm_data#229. EPSM's figures here include transport and site waste, and
CO2data's are production only.

### A new unit for an old one costs no carbon

Where a building already has FTX, the new unit's carbon equals the carbon of
the replacement the old unit was about to need, and the two cancel. The 1990
school shows it: the new units add 22,900 kg CO2e, and the replacements over
the period fall by the same amount, from two sets to one. The same rule holds
for windows and heat generators. It is the rule described under
[Carbon payback now counts replacements](#carbon-payback-now-counts-replacements),
and each row's `assumptions` say that existing parts are taken as replaced on
schedule since construction.

Two things follow that a reader of a ranking should know.

- The result depends on the construction year. Windows last 40 years. In the
  1990 school the old windows are due in 2030, so new windows in 2027 avoid one
  replacement and pay back in 3 years. In the 1965 school they are taken as
  replaced in 2005 and due in 2045, nothing is avoided, and the same windows
  pay back in 18 years. A school a few years older or younger can land on
  the other side.
- Walls and roofs get no such credit, because the structure is never replaced
  in the baseline. Facade insulation is itself replaced after 40 years, inside
  the 50 years, so it is counted twice. Roof insulation lasts 50 years and is
  counted once.

### How the ranking moves

Carbon saved over 50 years, in tonnes of CO2e, under three sets of rules:
EPSM's defaults (Boverket's factors held constant), Energimyndigheten's
scenario *Lokal miljöhänsyn*, where the factors for district heat and
electricity fall by about 65 and 40 % by the end of the period, and the
defaults without any replacements.

| | Constant factors | Falling factors | No replacements |
| --- | --- | --- | --- |
| **School from 1965** | | | |
| Walls | 11 | −6 | 24 |
| Roof | 22 | −16 | 22 |
| Windows | 5 | −6 | 5 |
| Ventilation | 233 | 97 | 249 |
| Heat pump | 355 | 70 | 463 |
| Envelope | 40 | −27 | 52 |
| Windows and FTX | 240 | 92 | 256 |
| Deep renovation | 245 | 13 | 282 |
| **School from 1990** | | | |
| Walls | −3 | −22 | 19 |
| Roof | −15 | −28 | −15 |
| Windows | 59 | 30 | 30 |
| Ventilation | 116 | 60 | 93 |
| Heat pump | 213 | 37 | 285 |
| Envelope | 42 | −20 | 35 |
| Windows and FTX | 175 | 90 | 123 |
| Deep renovation | 120 | −18 | 104 |

In all five buildings the heat pump saves most with constant factors, and
ventilation, alone or with windows, saves most or second most with falling
factors. Insulation saves little carbon with constant factors and costs more
than it saves with falling ones, because district heat is already low in
carbon. That ventilation and the heat pump come before the envelope holds under
all three sets of rules. The order between the heat pump and ventilation, and
whether the envelope is worth its carbon at all, depends on the factors.

### What these results leave out

- Hot water, and electricity for lighting and equipment. The energy in a row is
  space heating and fans (`energy_boundary`). They are the same before and
  after a renovation, so savings are not affected, but the totals are not a
  building's whole operating carbon.
- Carbon stored in bio-based materials. Boverket's factors leave it out, so
  wood fibre and stone wool are compared on fossil carbon alone, and nothing is
  released at the end of life either. `epsm_lca.assess_biogenic` reports what
  is stored, on its own.
- Refrigerant in the heat pump, and maintenance.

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

### Carbon payback now counts replacements

After the comparison with the published case, carbon payback was changed to
count replacements
([epsm#248](https://github.com/SB-Chalmers/epsm/issues/248)). Each replacement
is carbon spent in its year. A replacement the baseline would also have made is
not an extra outlay, and one the package makes unnecessary counts as saved. The
payback is the time from which the savings cover everything spent so far, for
the rest of the period. The paper's rule is simpler: it puts every replacement
at the start and does not look at the baseline's.

No other column changed. On the sample (2027–2076, constant factors, with the
render counted):

| Building | New windows | Envelope | Envelope, then heat pump in 2035 |
| --- | --- | --- | --- |
| Single-family house, 1970s | 27.4 → 27.4 years | 27.6 → 42.6 years | 14.2 → 14.2 years |
| Multi-family block, 1950s | 28.2 → 8.0 years | 16.0 → 8.0 years | 12.9 → 9.5 years |
| Multi-family block, 1970 | 25.7 → 23.0 years | 20.8 → 20.8 years | 14.7 → 14.7 years |

The payback moves both ways. On the single-family house the facade is renewed
after 40 years, the savings so far do not cover that, and the package is repaid
for good only after 42.6 years. The paybacks in the render table above were
computed with the old rule.

### The roof step on flat roofs

Both tables above were computed while the `envelope` package ran without its
roof step on the sample: its three models have flat roofs, and no roof
insulation was applied to a flat roof that a building holds as its top floor
([epsm_data#225](https://github.com/SB-Chalmers/epsm_data/issues/225)). With
the 150 mm roof board in the package, the sample gives (2027–2076, constant
factors):

| Building | Envelope: total | Saving | Carbon payback | Envelope, then heat pump in 2035 |
| --- | --- | --- | --- | --- |
| Single-family house, 1970s | 50.4 t | 0.4 t | 48.3 years | 18.8 years |
| Multi-family block, 1950s | 732 t | 195 t | 12.0 years | 11.5 years |
| Multi-family block, 1970 | 1 355 t | 154 t | 23.0 years | 15.7 years |

The roof board saves carbon on the 1950s block and costs more than it saves on
the other two. New windows are unchanged.

Which buildings lacked the roof step before the fix:

| Made with | Homes | Schools, preschools, offices before 1960 | Offices from 1960 |
| --- | --- | --- | --- |
| `Portfolio.from_archetypes` | no roof step | no roof step | roof step |
| `from_stock(detail="simple")` | no roof step | no roof step | roof step |
| `from_stock(detail="record")` | no roof step | roof step | roof step |

A record model of a school or an office holds its flat roof as a roof element,
so the roof board always fitted there and those results do not change.

The 1950s block shows the other direction. Its windows have a 40-year life
and are taken to have been renewed in 1995, so the baseline renews them again
in 2035 and 2075:

| New windows on the 1950s block | kg CO2e |
| --- | --- |
| New windows in 2027, with removal of the old ones | 45 010 |
| Energy saving per year, (833 808 − 754 052) ÷ 50 | 1 595 |
| Simple payback, 45 010 ÷ 1 595 | 28.2 years |
| Saved by 2035, 8 × 1 595 | 12 760 |
| Window renewal the baseline makes in 2035 and the package does not | about 45 000 |
| Carbon payback as reported | 8.0 years |

The simple payback asks when the energy savings alone repay the new windows. The
reported payback asks when the building with the package has emitted less than
the building without it, and stays so. From 2035 it has, because the building
without the package has by then bought windows too. The package's own renewal
in 2067 is covered by the savings up to then.

This follows two sources. EN 15978 counts the replacement of components whose
service life ends within the study period as module B4, for the building as it
is and for the renovated one alike. IEA EBC Annex 56, *Methodology for
Cost-Effective Energy and Carbon Emissions Optimization in Building Renovation*,
compares a renovation with an "anyway renovation": the work the building would
need in any case to stay in use, without better energy performance. Only what
the package adds to that counts against it. Sanjay confirmed this rule on 16
December 2026. For a payback on the package's own carbon alone, divide
`carbon_a1_a5_kgco2e + carbon_c_kgco2e` by the yearly difference in
`carbon_b6_kgco2e`, or pass `payback_with_replacements=False` to `epsm_lca`.

## What the check cannot show

- Whether the factors are right for the product that is installed. Boverket's
  values are generic, and the conservative column (typical × 1.25) is used.
- Whether the quantities and the energy are right. See
  [How the results were checked](validation.md) for the energy engines.
- Embodied carbon of a whole Swedish renovation against a published case, line
  by line. Windows are the one measure where Swedish sources state both
  quantities and factors. For the rest, the one case with both is a Dutch house.
- Choices of method. The recomputation follows the same rules as `epsm_lca`:
  existing parts are taken to have been replaced on schedule since construction,
  a replacement two years before the period ends counts in full for carbon, and
  carbon payback counts replacements net of the baseline's. [How far can I trust this?](trust.md)
  lists these.
