# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EPSM Development contributors
# License: See LICENSE at the project root.

"""Build the EPSM API reference from its NumPy-style docstrings.

Build with ``python -m sphinx -b html -W --keep-going docs build/docs`` after
installing EPSM with its ``docs`` extra and the EPSM sibling packages.
"""

project = "EPSM"
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]

napoleon_numpy_docstring = True
napoleon_google_docstring = False
autoclass_content = "class"
autodoc_typehints = "none"  # Types and units are explained in NumPy sections.
autodoc_member_order = "bysource"

root_doc = "index"
exclude_patterns = ["_build", "*.md", "assets"]
html_theme = "alabaster"
