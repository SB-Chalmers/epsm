"""Deprecated name for :mod:`epsm.record_assembly`.

``epsm.legacy_records`` was renamed to ``epsm.record_assembly`` in the December 2026
release, because it is the supported way to turn Database evidence into a model,
not a legacy path. Importing the old name returns the same module object, so
``EPSMBuilding``, ``ModelPolicy`` and patches made through either name behave the
same. The alias will be removed in a later release; import ``epsm.record_assembly``.
"""

import sys
import warnings

from . import record_assembly

warnings.warn(
    "epsm.legacy_records is deprecated; import epsm.record_assembly instead",
    DeprecationWarning,
    stacklevel=2,
)
sys.modules[__name__] = record_assembly
