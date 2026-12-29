"""A line that says how many buildings are done, for long runs in a notebook."""

from __future__ import annotations

import sys
from time import monotonic

from .logging import _handlers


def in_notebook():
    """Whether the code runs in a Jupyter notebook, without importing IPython."""
    ipython = sys.modules.get("IPython")
    shell = ipython.get_ipython() if ipython is not None else None
    return type(shell).__name__ == "ZMQInteractiveShell"


def with_progress(results, total, show=None):
    """List ``results``, and keep one line up to date while they arrive."""
    if show is None:
        show = in_notebook()
    if not show:
        return list(results)
    done, started = [], monotonic()
    if not _handlers:
        print(
            "For a detailed log, run epsm.configure_logging() first.", file=sys.stdout
        )

    def write():
        seconds = monotonic() - started
        spent = f"{seconds:.0f} s" if seconds < 120 else f"{seconds / 60:.0f} min"
        line = f"{len(done)} of {total} buildings done ({spent})"
        print(f"\r{line:<50}", end="", file=sys.stdout, flush=True)

    write()
    try:
        for result in results:
            done.append(result)
            write()
    finally:
        print(file=sys.stdout, flush=True)
    return done
