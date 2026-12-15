"""EPSM platform entry point; importing it performs no catalogue or file I/O."""

import logging as _stdlib_logging
from importlib.metadata import PackageNotFoundError as _PackageNotFoundError
from importlib.metadata import version as _package_version

from epsm_core import HVACSystem, OperationProfile, Weather
from epsm_data import (
    Archetype,
    Component,
    ConstructionSet,
    Element,
    EnvironmentalFactor,
    Layer,
    Material,
)
from epsm_lca import (
    AnnualEnergy,
    AssessmentSettings,
    RenovationResult,
    assess_renovation,
)
from epsm_lca.renovation_result import StageResult

from .archetypes import ArchetypeApplicationReport
from .building import Building
from .cache import EvaluationCache
from .io import load_bundle_metadata
from .logging import configure_logging, reset_logging
from .packages import RenovationPackage, StagedPackage
from .portfolio import Portfolio
from .provenance import evaluation_identity
from .requirements import (
    output_capabilities,
    output_requirements,
    preflight,
    validate_outputs,
)
from .results import EnergyResult, Evaluation, Results
from .sample import sample

try:
    # pyproject.toml is the single source of the version.
    __version__ = _package_version("epsm")
except (
    _PackageNotFoundError
):  # pragma: no cover - source tree without installed metadata
    __version__ = "0+unknown"
__all__ = [
    "configure_logging",
    "reset_logging",
    "evaluation_identity",
    "Building",
    "Portfolio",
    "RenovationPackage",
    "StagedPackage",
    "sample",
    "ArchetypeApplicationReport",
    "Weather",
    "HVACSystem",
    "OperationProfile",
    "AssessmentSettings",
    "AnnualEnergy",
    "RenovationResult",
    "StageResult",
    "assess_renovation",
    "EnvironmentalFactor",
    "Material",
    "Layer",
    "Component",
    "Element",
    "ConstructionSet",
    "Archetype",
    "EvaluationCache",
    "EnergyResult",
    "Evaluation",
    "Results",
    "load_bundle_metadata",
    "output_requirements",
    "output_capabilities",
    "preflight",
    "validate_outputs",
]

# A library emits no output until its host selects handlers.

_stdlib_logging.getLogger("epsm").addHandler(_stdlib_logging.NullHandler())
