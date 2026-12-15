"""EPSM platform entry point; importing it performs no catalogue or file I/O."""

import logging as _stdlib_logging
from importlib.metadata import PackageNotFoundError as _PackageNotFoundError
from importlib.metadata import version as _package_version

from .building import Building
from .logging import configure_logging, reset_logging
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
    "sample",
    "configure_logging",
    "reset_logging",
]

# A library emits no output until its host selects handlers.

_stdlib_logging.getLogger("epsm").addHandler(_stdlib_logging.NullHandler())
