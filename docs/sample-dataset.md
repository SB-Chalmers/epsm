# Sample dataset

The sample dataset lets the quickstart and documentation examples run offline,
without PostGIS or licensed data. It holds three Gothenburg buildings, one year
of SMHI-derived weather and a snapshot of the EPSM Data catalogue. It is
published as a versioned zip on the EPSM GitHub releases.

## Loading it

```python
import epsm

sample = epsm.sample()
portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
```

`epsm.sample()` looks for the dataset in this order: the `path` you pass (a
folder or the zip), the `EPSM_SAMPLE` environment variable, and the copy it
unpacked earlier into `~/.cache/epsm/sample` (or `$XDG_CACHE_HOME`), and last the
zip on the EPSM GitHub releases (tag `sample-2026.12`), which it downloads once and
accepts only if its SHA-256 matches the one pinned in `epsm.sample`. It checks
every file against the manifest before use. Each building is the footprint
extruded by its storey count and completed with its Data archetype;
`building.assumptions` lists what was assumed, including district heating as the
heating supply unless you pass `heating=`. Reading the footprints needs
`epsm_core[gis]`, which the `examples` extra installs.

## Contents

```text
epsm-sample-gothenburg-2026.12/
  manifest.json        format, version, sources, licences and a SHA-256 per file
  ATTRIBUTION.md       licence and attribution for each file
  buildings.geojson    three OSM footprints with storeys, year and archetype ID
  catalogue.json       epsm_data catalogue export (epsm-catalogue --export)
  weather/
    gothenburg_71420_2023.epw        2023 weather, SMHI station Göteborg A
    gothenburg_71420_2023.epw.json   smhi2epw receipt: every source response
```

The zip sits next to a `.sha256` file. Check it before unpacking.

| Building | Selection | Archetype rule |
| --- | --- | --- |
| `single-family-1970s` | House in Askim | `Catalogue.for_year("single_family", year)` |
| `multi-family-1950s` | Apartment block in Kungsladugård | `Catalogue.for_year("multi_family", year)` |
| `multi-family-1970` | Apartment block in Hammarkullen | `Catalogue.for_year("multi_family", year)` |

`buildings.geojson` follows RFC 7946, with WGS84 coordinates. Each feature
records:

- its OSM way, version and timestamp;
- the building tags it was read from;
- `storeys`, `construction_year` and `storey_height_m`, each with a `*_source` field.

The source is either the OSM tag or `assumed`. An assumed value comes from
[`datasets/sample/sample.toml`](../datasets/sample/sample.toml). Archetypes use
the `existing` state.

Load the footprints in a metric CRS with Core:

```python
from epsm_core.gis import footprints_from_geojson

footprints = footprints_from_geojson("buildings.geojson", target_crs="EPSG:3006")
geometry = footprints[0].geometry(
    storeys=footprints[0].properties["storeys"],
    storey_height_m=footprints[0].properties["storey_height_m"],
)
```

`epsm.sample()` will download, verify and load this dataset once the
Portfolio API is agreed (epsm#113).

## Sources and licences

| File | Source | Licence |
| --- | --- | --- |
| `buildings.geojson` | OpenStreetMap | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), © OpenStreetMap contributors |
| `weather/*` | SMHI open data, processed by smhi2epw | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `weather/*`, when the receipt shows gap recovery | Copernicus ERA5 through Open-Meteo | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `catalogue.json` | EPSM Data | MIT; upstream sources are listed in the export |

`buildings.geojson` is a derivative database of OpenStreetMap, so it stays
under ODbL 1.0 when you share it further. The catalogue export leaves out
licensed EPD values. No Database records, EPC data or Lantmäteriet data are
included.

## Rebuilding

A build needs network access to `overpass-api.de`,
`opendata-download-metobs.smhi.se`, `opendata-download-metanalys.smhi.se` and,
for gap recovery, `archive-api.open-meteo.com`. Install `epsm_core[gis]`,
`epsm_data` and `smhi2epw`, then run:

```sh
python scripts/build_sample_dataset.py datasets/sample/sample.toml --out dist/sample
python scripts/build_sample_dataset.py --check dist/sample/epsm-sample-gothenburg-2026.12
```

The configuration pins the OSM date, so Overpass answers as it did on that
date. Each building is the lowest-numbered matching way in its bounding box,
and ways that record `building:levels` are preferred. A rebuild therefore
selects the same buildings. The weather year and station are pinned too.

`--check` works offline. It verifies the following:

- every checksum matches;
- every file has a stated source and licence;
- every footprint extrudes;
- every archetype ID exists in the installed catalogue;
- the EPW holds a full year of hourly rows.

To publish a new version, change `version` in the configuration. Then attach
the zip and its `.sha256` to the EPSM release.

The offline tests in `tests/test_sample_dataset_build.py` use recorded-shape
inputs. They need `epsm_core[gis]` and `epsm_data`. They are not part of the
pull-request metadata job.
