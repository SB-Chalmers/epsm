# The EPSM platform

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/welcome/epsm-dark.png">
  <img src="assets/welcome/epsm.png" width="160" height="160" alt="EPSM platform — connected building model">
</picture>

Welcome to EPSM. The platform brings building evidence, physical models, energy simulation and climate
assessment into one research workflow. Use the Python libraries for a single
building or a repeatable experiment, and the web application to work visually.
Each package has one job and keeps the inputs, assumptions and results available
for inspection.

## A building, from inputs to comparison

![EPSM platform in six steps: describe the building, choose renovations, simulate the year, get the energy use, add impact and cost, and compare, around a cutaway of an apartment block with its new facade partly in place](assets/welcome/Figure_03a_epsm_simulation_platform.png)

Describe the building, choose renovations and an energy engine, then compare energy,
climate impact and life-cycle cost. S, F, FT and FTX are natural, exhaust, supply and
exhaust, and heat-recovery ventilation. The AI surrogate is planned and is not part of
the packages yet: today the engines are RC and EnergyPlus.

The drawing is conceptual, but the comparison bars are results. They show
`multi-family-1950s` from the [sample dataset](sample-dataset.md), before and after a
staged renovation (envelope in 2027, heat pump in 2035), from `evaluate()` with the RC
engine and its default settings: 2023 weather, the years 2027 to 2076 and a 3 % real
discount rate. The building is typical for its type and age, not a measured one, and
the heat pump uses a proxy climate factor. In this example the renovation cuts energy
and climate impact but costs more over the period.

Delivered energy covers space heating and ventilation fans. Cooling and hot water
demand are separate, and engine capabilities differ.

## Choose where to start

| What you want to do | Start here |
| --- | --- |
| Try a complete building and renovation example | [Tutorial](tutorial.md), [installation](../README.md#getting-started) and [worked notebooks](../examples/README.md) |
| Get weather for a site | [Weather for a study](https://github.com/SB-Chalmers/smhi2epw/blob/dev/docs/weather-for-a-study.md) |
| Author or inspect a physical building | [Core building guide](https://github.com/SB-Chalmers/epsm_core/blob/main/docs/physical-building.md) and [geometry lessons](https://github.com/SB-Chalmers/epsm_core/blob/main/demo/README.md) |
| Find materials, constructions and operating assumptions | [Data catalogue](https://github.com/SB-Chalmers/epsm_data/blob/main/README.md) and [using Data in a study](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/using-data-in-a-study.md) |
| Explore Swedish building evidence | [Database introduction](https://github.com/SB-Chalmers/epsm_db/blob/main/README.md) and [select buildings for a study](https://github.com/SB-Chalmers/epsm_db/blob/dev/docs/multi_building_selection.md) |
| Prepare a local or cluster experiment | [Reusable Workflows guide](https://github.com/SB-Chalmers/epsm_workflows/blob/main/docs/reusable-workflows.md) |
| Work in the web application | [Studio setup and rebuild status](https://github.com/SB-Chalmers/epsm_studio/blob/main/README.md) |
| Contribute or design an interface | [Developer handbook](https://github.com/SB-Chalmers/epsm_development/blob/main/README.md) and [Studio visual design manual](https://github.com/SB-Chalmers/epsm_studio/blob/main/docs/design/README.md) |

## Meet the packages

The Pocket CAD icons identify the same package in documentation and interfaces.
Their shared grid, room geometry and restrained red accent make them a family;
the symbol tells you which job a package owns. Names remain visible beside icons.

| Icon | Repository | What it helps you do |
| --- | --- | --- |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm-dark.png"><img src="assets/brand/epsm.png" width="32" height="32" alt="EPSM platform"></picture> | [EPSM](https://github.com/SB-Chalmers/epsm) | Author a building, select an energy engine and inspect combined energy and climate results through one Python interface. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_core-dark.png"><img src="assets/brand/epsm_core.png" width="32" height="32" alt="Core — physical building"></picture> | [Core](https://github.com/SB-Chalmers/epsm_core) | Create physical building geometry, quantities and renovation states; compile and run EnergyPlus. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_data-dark.png"><img src="assets/brand/epsm_data.png" width="32" height="32" alt="Data — layered construction"></picture> | [Data](https://github.com/SB-Chalmers/epsm_data) | Reuse and author materials, layered constructions, operating profiles, assessment factors and renovation measures. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_db-dark.png"><img src="assets/brand/epsm_db.png" width="32" height="32" alt="Database — source evidence"></picture> | [Database](https://github.com/SB-Chalmers/epsm_db) | Ingest, query and inspect Swedish building evidence with its sources, coverage and quality findings. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_rc-dark.png"><img src="assets/brand/epsm_rc.png" width="32" height="32" alt="RC — thermal circuit"></picture> | [RC](https://github.com/SB-Chalmers/epsm_rc) | Calculate hourly thermal behaviour using an explicitly selected reduced model of the shared physical building. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_lca-dark.png"><img src="assets/brand/epsm_lca.png" width="32" height="32" alt="LCA — material and climate assessment"></picture> | [LCA](https://github.com/SB-Chalmers/epsm_lca) | Assess material changes and supplied annual energy, and compare the climate impact of renovation steps. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_workflows-dark.png"><img src="assets/brand/epsm_workflows.png" width="32" height="32" alt="Workflows — connected execution steps"></picture> | [Workflows](https://github.com/SB-Chalmers/epsm_workflows) | Design experiments, explore renovation alternatives and execute prepared cases locally or through Slurm. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_studies-dark.png"><img src="assets/brand/epsm_studies.png" width="32" height="32" alt="Studies — research records"></picture> | [Studies](https://github.com/SB-Chalmers/epsm_studies) | Record research protocols, compare energy results and retain study evidence and historical archives. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/smhi2epw-dark.png"><img src="assets/brand/smhi2epw.png" width="32" height="32" alt="smhi2epw — weather observations"></picture> | [smhi2epw](https://github.com/SB-Chalmers/smhi2epw) | Build complete-year EnergyPlus weather files from Swedish observations and inspect documented recovery steps. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_viewer-dark.png"><img src="assets/brand/epsm_viewer.png" width="32" height="32" alt="Viewer — geometry inspection"></picture> | [Viewer](https://github.com/SB-Chalmers/epsm_viewer) | Inspect supplied building scenes in a browser or Python notebook, with selection and camera controls. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_studio-dark.png"><img src="assets/brand/epsm_studio.png" width="32" height="32" alt="Studio — visual workspace"></picture> | [Studio](https://github.com/SB-Chalmers/epsm_studio) | Work through application forms, projects, settings and requested jobs, with adapters to the scientific packages. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="assets/brand/epsm_development-dark.png"><img src="assets/brand/epsm_development.png" width="32" height="32" alt="Development — developer handbook"></picture> | [Development](https://github.com/SB-Chalmers/epsm_development) | Find shared engineering guidance, writing conventions, worked examples and contribution templates. |

## The definitions behind the building

![EPSM data model in six steps: gather the data, describe materials, build up a wall from a 1961 to 1975 apartment block and group it into shearing layers, assemble the building with its U-values, sort into typical buildings, and fill in daily use, ventilation and air leakage](assets/welcome/Figure_03_epsm_data_model.png)

Data provides reusable construction and operating definitions with their sources.
Core assigns them to physical geometry and calculates quantities. The wall and the
U-values in the figure are the catalogue's multi-family archetype for 1961–1975
(`mf_se02`), existing and after the standard renovation. The coloured groups follow Stewart
Brand's shearing layers: the parts of a building that change at different rates. The
archetypes also carry a window share and are used across three climate zones. See the
[Data catalogue](https://github.com/SB-Chalmers/epsm_data) to explore or author
these inputs. Editable SVG versions of the
[data model](assets/welcome/Figure_03_epsm_data_model.svg) and
[simulation overview](assets/welcome/Figure_03a_epsm_simulation_platform.svg)
are available for reports.

## How a calculation fits together

Start with a physical building. Its geometry may be authored directly or assembled
from selected evidence. Assign constructions and operating assumptions, provide
weather, then choose an energy engine. The same physical model can support an
EnergyPlus calculation or an explicitly reduced RC calculation. Their numerical
methods and supported assumptions differ.

```mermaid
flowchart LR
    DB["Database: selected building evidence"] --> E["EPSM: assemble and evaluate"]
    D["Data: constructions and operating inputs"] --> E
    U["Your authored geometry and assumptions"] --> E
    E --> B["Core: physical Building and renovation states"]
    B --> EP["Core: EnergyPlus execution"]
    B --> RC["RC: reduced thermal calculation"]
    W["Explicit EPW weather: local file or smhi2epw"] --> EP
    W --> RC
    EP --> EN["Energy results"]
    RC --> EN
    B --> Q["Core: material quantities and changes"]
    Q --> L["LCA: climate assessment"]
    EN --> L
    F["Declared material and energy impact factors"] --> L
```

Arrows show information passed during an evaluation; they are not an installation
dependency graph. Existing local weather and directly authored buildings work
without a database connection. Climate assessment can use explicitly supplied
annual energy without running an energy engine.

Workflows prepares and executes repeated evaluations, records attempts and
collects results. Studies records the research question and protocol and checks
comparisons. Viewer draws Core's portable scene data. Studio supplies the web
application and its adapters. The Development handbook explains how to maintain
these responsibilities; it is documentation rather than a runtime package.

## Keep the meaning clear

Source evidence describes what is known about a building. Catalogue selections,
procedural geometry and model reduction introduce assumptions. Keep both visible
and inspect missing information before running a study. The illustrative presets
in examples are teaching inputs, not measured building records.

Core owns physical geometry and quantities. Data owns reusable definitions and
sourced factors. RC and EnergyPlus own their respective energy calculations; LCA
owns the meaning of climate results. A completed run or a passing software check
does not establish prediction accuracy for measured buildings.

The repositories develop independently. Use the
[reviewed compatibility information](../README.md#tested-package-combination) when
installing coordinated packages, and read each package's prerequisites and
limitations. Some distributions require access to private EPSM repositories.

Studio's [frontend rebuild](https://github.com/SB-Chalmers/epsm_studio/tree/main)
now lives on `main`. The previous application's source remains in Git history.
The rebuild demonstrates workflows with illustrative authentication and
calculations; production services remain planned. Consult Studio's README for
its current scope and setup.
Viewer's README retains its current candidate status and documents private artifact
installation; consult its release documentation for publication evidence.
The [design manual](https://github.com/SB-Chalmers/epsm_studio/blob/main/docs/design/README.md)
defines the shared visual language without changing either application's
scientific behaviour.

## People and support

Developed at Chalmers University of Technology as part of the EPSM research platform.

**Funding**: Swedish Energy Agency (Project ID: P2024-04053)

**Partners**:

- Lindholmen Science Park AB
- Sinom AB
- Stiftelsen Chalmers Industriteknik

**Team**:

- **Lead Developer**: Sanjay Somanath
- **Principal Investigator**: Alexander Hollberg
- **Contributors**: Yinan Yu, Dag Wästberg

<p align="center">
  <img src="assets/welcome/logos.png" width="100%" alt="Chalmers University of Technology, Chalmers Industriteknik, Sinom, Lindholmen Science Park and Swedish Energy Agency logos">
</p>
