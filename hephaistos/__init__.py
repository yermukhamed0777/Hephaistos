"""Hephaistos: the public Python entry point for Metron.

``Metron`` loads or constructs one cantilever case through the same validation
used by the command line, optionally with an explicit material catalog, and
runs the existing solver.

    from hephaistos import Metron
    result = Metron.from_file("cases/support_arm_reference.json").report()
"""

from __future__ import annotations

from metron._version import __version__
from metron.case import CaseValidationError

from .api import Metron

__all__ = ["CaseValidationError", "Metron", "__version__"]
