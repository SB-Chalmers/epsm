# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.
"""Run the researcher journey on an installed EPSM, as a new user would.

Run it from outside a source checkout, after ``pip install "epsm[all]"``. It
builds two archetype buildings, evaluates a ready-made renovation package with
the RC engine and the weather file bundled with epsm_rc, and checks that every
row has energy, carbon and cost. It also simulates one building with no engine
named, which must run RC with its default settings, and that epsm requires
epsm_rc without an extra. With ``--sample`` it also
runs the README example on ``epsm.sample()``, which downloads the published
sample dataset.
No EnergyPlus installation is needed.

Examples
--------
::

    python -m pip install "epsm[all]"
    python -I scripts/check_fresh_install.py --directory build/fresh-install
"""

from __future__ import annotations

import argparse
import json
import sys
from importlib import metadata
from importlib.resources import files
from pathlib import Path

PACKAGES = (
    "epsm",
    "epsm_core",
    "epsm_data",
    "epsm_lca",
    "epsm_rc",
    "epsm_db",
    "epsm_workflows",
    "epsm_studies",
    "smhi2epw",
)
FACTORS = {"district_heat": 0.056, "electricity": 0.037}
PRICES = {"district_heat": 1.225, "electricity": 2.0632}


def installed_versions(*, allow_checkout=False):
    """Return the installed version of every EPSM package, or fail on a gap.

    A package imported from a source checkout instead of an installed
    distribution is refused, so the check cannot pass on the repository's code.
    """
    versions, problems = {}, []
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            problems.append(f"{name} is not installed")
            continue
        location = Path(__import__(name).__file__).resolve()
        if allow_checkout:
            continue
        if (
            "site-packages" not in location.parts
            and "dist-packages" not in location.parts
        ):
            problems.append(f"{name} is imported from {location}, not an installation")
    if problems:
        raise SystemExit("Fresh install incomplete: " + "; ".join(problems))
    return versions


def archetype_journey(directory):
    """Evaluate the envelope package on two archetype buildings with RC."""
    from epsm_core import Weather
    from shapely.geometry import box

    import epsm

    weather = Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")
    portfolio = epsm.Portfolio.from_archetypes(
        [
            dict(
                footprint=box(0, 0, 12, 9),
                category="single_family",
                construction_year=1975,
                storeys=2,
                storey_height_m=2.7,
                identifier="house",
            ),
            dict(
                footprint=box(0, 0, 30, 12),
                category="multi_family",
                construction_year=1955,
                storeys=3,
                storey_height_m=2.8,
                identifier="block",
            ),
        ],
        weather=weather,
    )
    report = portfolio.check()
    if not report.ready:
        raise SystemExit(f"Archetype buildings are not ready: {report}")
    envelope = epsm.RenovationPackage.standard("envelope")
    results = portfolio.evaluate(
        [envelope],
        factors=FACTORS,
        prices=PRICES,
        directory=directory / "runs",
    )
    rows = results.rows
    if len(rows) != 4:
        raise SystemExit(
            f"Expected 4 rows (2 buildings x baseline + 1), got {len(rows)}"
        )
    for row in rows:
        if row["status"] == "failed" or not row["delivered_kwh"]:
            raise SystemExit(f"{row['building']}/{row['package']}: {row['missing']}")
    if not all(row["carbon_b6_kgco2e"] for row in rows):
        raise SystemExit("A row has no operational climate impact")
    results.export(directory / "archetype-results.csv", overwrite=True)
    return [
        {key: row[key] for key in ("building", "package", "status", "delivered_kwh")}
        for row in rows
    ]


def default_engine_run(directory):
    """Simulate one archetype building with no engine named: RC, no EnergyPlus."""
    from epsm_core import Weather
    from shapely.geometry import box

    import epsm

    weather = Weather.from_epw(files("epsm_rc") / "data/epw/goteborg.epw")
    portfolio = epsm.Portfolio.from_archetypes(
        [
            dict(
                footprint=box(0, 0, 12, 9),
                category="single_family",
                construction_year=1975,
                storeys=2,
                storey_height_m=2.7,
                identifier="house",
            )
        ],
        weather=weather,
    )
    required = [
        r
        for r in metadata.requires("epsm") or []
        if "extra==" not in r.replace(" ", "")
    ]
    if not any(r.replace("-", "_").startswith("epsm_rc") for r in required):
        raise SystemExit(
            "epsm does not require epsm_rc; plain `pip install epsm` lacks RC"
        )
    evaluation = portfolio.buildings[0].simulate(weather=weather, directory=directory)
    if evaluation.energy.engine != "epsm_rc":
        raise SystemExit(f"Default engine is {evaluation.energy.engine}, not RC")
    if not evaluation.diagnostics["engine_assumptions"]:
        raise SystemExit("The default RC settings were not listed as assumptions")
    return evaluation.energy.engine


def sample_journey(directory):
    """Run the README example on the published sample dataset."""
    import epsm

    sample = epsm.sample()
    portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
    portfolio.check()
    envelope = epsm.RenovationPackage.standard("envelope")
    results = portfolio.evaluate([envelope], factors=FACTORS, directory=directory)
    if not results.rows or all(row["delivered_kwh"] is None for row in results.rows):
        raise SystemExit("The README example gave no energy results")
    return len(results.rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument(
        "--sample",
        action="store_true",
        help="also run the README example on epsm.sample() (downloads the dataset)",
    )
    parser.add_argument(
        "--allow-checkout",
        action="store_true",
        help="accept editable installs from a source checkout (for trying the script)",
    )
    options = parser.parse_args(argv)
    directory = options.directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)

    receipt = {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "versions": installed_versions(allow_checkout=options.allow_checkout),
        "archetype_rows": archetype_journey(directory / "archetypes"),
        "default_engine": default_engine_run(directory / "default-engine"),
    }
    if options.sample:
        receipt["sample_rows"] = sample_journey(directory / "sample")
    path = directory / "fresh-install-receipt.json"
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
