"""EPSM: building energy, climate impact and cost of renovation, for one building or many.

First steps::

    import epsm

    sample = epsm.sample()                      # three buildings and a weather file
    portfolio = epsm.Portfolio(sample.buildings, weather=sample.weather)
    portfolio.check()                           # is every building ready to run?
    package = epsm.RenovationPackage.standard("envelope")
    results = portfolio.evaluate([package])     # energy, climate impact and cost
    results.table()                             # also .plot("carbon"), .export("results.xlsx")

Printing any of these objects names the next step. The ready-made packages are
``"envelope"``, ``"windows_ftx"``, ``"deep"`` and ``"heat_pump"``.
``epsm.renovation_options()`` lists the measures to build your own from.
``epsm.StagedPackage`` applies packages in given years. RC is the default engine
everywhere and is installed with epsm; ``engine="energyplus"`` needs EnergyPlus
24.2 on this machine.

The tutorial is at https://github.com/SB-Chalmers/epsm/blob/main/docs/tutorial.md.
Importing ``epsm`` reads no catalogue and no files.
"""

import logging as _stdlib_logging
from importlib.metadata import PackageNotFoundError as _PackageNotFoundError
from importlib.metadata import version as _package_version

from .building import Building
from .logging import configure_logging, reset_logging
from .options import renovation_options
from .packages import RenovationPackage, StagedPackage
from .portfolio import Portfolio
from .sample import sample

try:
    # pyproject.toml is the single source of the version.
    __version__ = _package_version("epsm")
except (
    _PackageNotFoundError
):  # pragma: no cover - source tree without installed metadata
    __version__ = "0+unknown"

#: The agreed top level. Everything else is imported from the module or package
#: that owns it, for example ``epsm_core.Weather`` or ``epsm.results.Evaluation``.
__all__ = [
    "Building",
    "Portfolio",
    "RenovationPackage",
    "StagedPackage",
    "renovation_options",
    "sample",
    "configure_logging",
    "reset_logging",
]

# A library emits no output until its host selects handlers.

_stdlib_logging.getLogger("epsm").addHandler(_stdlib_logging.NullHandler())
