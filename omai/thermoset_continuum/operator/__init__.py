"""Operator layer for the thermoset-continuum domain."""
from __future__ import annotations

from omai.thermoset_continuum.operator import dimensions_registry as _dims  # noqa: F401
from omai.thermoset_continuum.operator import vocabulary as _vocab  # noqa: F401
from omai.thermoset_continuum.operator.edges import EDGES
from omai.thermoset_continuum.operator.nodes import NODES

__all__ = ["EDGES", "NODES"]
