# EPSM

<!-- EPSM introduction: Pocket CAD -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/welcome/epsm-dark.png">
  <img src="docs/assets/welcome/epsm.png" width="160" height="160" alt="EPSM — The platform: an open building cell with one active inner wall.">
</picture>

Welcome to EPSM, a research platform for exploring buildings and renovation
choices. Build a physical model, choose an energy engine and compare energy use,
climate impact and life-cycle cost through one Python interface. Each evaluation keeps its
inputs, assumptions and results available for inspection.

**[Explore the EPSM platform →](docs/platform.md)**
<!-- /EPSM introduction -->

## Start here

New to EPSM? Three steps take you from nothing to a renovation comparison you can
read:

1. **Install** EPSM and its packages ([Getting started](#getting-started)).
2. **Get the sample**: three open Gothenburg buildings and their weather
   ([sample dataset](docs/sample-dataset.md)).
3. **Follow the [tutorial](docs/tutorial.md)**: check the buildings, evaluate
   renovation packages, read energy, climate and cost results, and see what each
   number rests on. Its examples run as a test.

The tutorial ends with links to the guide for each package: weather, building
data, the building database, running at scale and looking at results in 3D.

[![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=githubactions&logoColor=white)](https://github.com/SB-Chalmers/epsm/actions/workflows/ci.yml) [![Releases](https://img.shields.io/badge/releases-GitHub-181717?logo=github&logoColor=white)](https://github.com/SB-Chalmers/epsm/releases) [![Issues](https://img.shields.io/badge/issues-GitHub-181717?logo=github&logoColor=white)](https://github.com/SB-Chalmers/epsm/issues)

## From building inputs to renovation choices

![EPSM platform in six steps: describe the building, choose renovations, simulate the year, get the energy use, add impact and cost, and compare, around a cutaway of an apartment block with its new facade partly in place](docs/assets/welcome/Figure_03a_epsm_simulation_platform.png)

Follow one building from its inputs to a comparison of energy, climate impact and
cost. The drawing is conceptual. The bars are real results for the sample dataset's
1950s apartment block; the platform guide says how they were made. The AI surrogate
is planned and not yet part of the packages. See the
[platform guide](docs/platform.md) for package roles, the construction data model
and each engine's scope.

<a id="install-and-examples"></a>

## Getting started

Requires Python 3.11+ and Git. The EPSM packages are installed from their public
GitHub repositories. To try unreleased work, replace `@main` with `@dev` in every line.

```sh
git clone https://github.com/SB-Chalmers/epsm.git
cd epsm
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install \
  "smhi2epw @ git+https://github.com/SB-Chalmers/smhi2epw.git@main" \
  "epsm_data @ git+https://github.com/SB-Chalmers/epsm_data.git@main" \
  "epsm_core @ git+https://github.com/SB-Chalmers/epsm_core.git@main" \
  "epsm_lca @ git+https://github.com/SB-Chalmers/epsm_lca.git@main" \
  "epsm_rc @ git+https://github.com/SB-Chalmers/epsm_rc.git@main" \
  -e '.[examples]'
```

```python
import epsm

sample = epsm.sample()          # three open Gothenburg buildings and their weather
portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
portfolio.check()

envelope = epsm.RenovationPackage.standard("envelope")
results = portfolio.evaluate([envelope], factors={"district_heat": 0.056, "electricity": 0.037})
results.table()
```

`evaluate()` compares renovation packages, including staged ones, on energy,
climate impact and cost, and every row states its coverage and assumptions. The
[quickstart notebook](examples/00_quickstart.ipynb) walks through it with both
engines, and the [tutorial](docs/tutorial.md) explains each step and how to read
the results. `epsm.sample()` needs the [sample dataset](docs/sample-dataset.md) on
your machine. Every call uses the RC engine, which is installed with epsm, unless you
pass `engine="energyplus"`.
EnergyPlus simulations need EnergyPlus 24.2, installed separately
([which build](https://github.com/SB-Chalmers/epsm_core#getting-started)).

## Documentation

**[API reference for every EPSM package](https://sb-chalmers.github.io/epsm/)**: one site
with the reference of each package at the versions tested together, published at each
platform release.

- [Tutorial: from buildings to a renovation decision](docs/tutorial.md) (start here)
- [Detailed guide and shared development environment](docs/guide.md)
- [Buildings, packages and results](docs/portfolio.md)
- [How far can I trust this?](docs/trust.md)
- [How the results were checked](docs/validation.md)
- [Worked notebooks](examples/README.md)
- [Sample dataset](docs/sample-dataset.md)
- [Platform and package overview](docs/platform.md)
- [Compatibility and verification](docs/platform-compatibility.md)
- [Release notes](RELEASE_NOTES.md)

Researcher guides in the other packages:
[weather](https://github.com/SB-Chalmers/smhi2epw/blob/dev/docs/weather-for-a-study.md),
[building data](https://github.com/SB-Chalmers/epsm_data/blob/dev/docs/using-data-in-a-study.md),
[selecting buildings from the database](https://github.com/SB-Chalmers/epsm_db/blob/dev/docs/multi_building_selection.md),
[staged renovation in Core](https://github.com/SB-Chalmers/epsm_core/blob/dev/docs/staged-renovation.md),
[package studies at scale](https://github.com/SB-Chalmers/epsm_workflows/blob/dev/docs/package-studies-at-scale.md),
[comparing packages as a study](https://github.com/SB-Chalmers/epsm_studies/blob/dev/docs/package-comparison.md) and
[looking at results in 3D](https://github.com/SB-Chalmers/epsm_viewer/blob/dev/docs/view-a-building.md).

<details>
<summary>Tested package combination</summary>

### Tested package combination

This combination is the **EPSM 2026.12** platform release.
[compatibility.json](compatibility.json) records its name (`platform`), the reviewed
versions and exact commits. See the [detailed guide](docs/guide.md#tested-package-combination) for scope.

<!-- compatibility-table:start -->
| Package | Version | Tested commit |
| --- | --- | --- |
| `epsm` | 0.8.0rc1 | `self` |
| `epsm_core` | 0.10.0 | `8a260726e354b049e7459aeb7c167aeca4e6ef5d` |
| `epsm_data` | 0.9.0rc1 | `fc782815d4031364e392d9874d5ed892f4be1221` |
| `epsm_db` | 0.6.1 | `ae7e38c99685ea765ec558bee593c9a062c6fae5` |
| `epsm_lca` | 0.5.0 | `0c996ac87e6d818136f119e861b08ad9f048fafc` |
| `epsm_rc` | 0.12.0 | `59102e13e3eeb3bd6ea461ceab6e8b492aeade99` |
| `epsm_studies` | 0.5.1 | `2b4742938da12c9bb8b6519747ac2bd53eb4a770` |
| `epsm_viewer` | 0.1.0 | `f2c847b9cd44280b7cf21803acfefa6e49e78b1b` |
| `epsm_workflows` | 0.6.2 | `7249101c9ac8a3500da86ab94ca4f97d71dd1d53` |
| `smhi2epw` | 1.3.0 | `6792b2a4d1bc6a7bdcd1bd77b35dd0ff704f2b29` |
<!-- compatibility-table:end -->

</details>

## How to cite

If you use EPSM in research, please cite the version you used, and name the
platform release, for example "EPSM 2026.12", so readers can find the tested
package combination. GitHub's "Cite this repository" button gives the reference
from [CITATION.cff](CITATION.cff).

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to make a change. Researchers outside
the core team who want to contribute: see
[Contributing as an outside researcher](https://github.com/SB-Chalmers/epsm_development/blob/main/docs/contributing-for-researchers.md).

## License

[MIT](LICENSE).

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
  <img src="docs/assets/welcome/logos.png" width="100%" alt="Chalmers University of Technology, Chalmers Industriteknik, Sinom, Lindholmen Science Park and Swedish Energy Agency logos">
</p>
