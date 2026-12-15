r"""Symbol dimensions of the device-thermal formulas.

\kappa and G_{int} are registered by thermal transport and composites.
F_{\mathrm{heat}} is a function head, not a symbol, so it has no entry.
"""
from __future__ import annotations

from omai.operator.dimcheck import register_symbol_dimensions
from omai.operator.dimensions import POWER_DENSITY, TEMPERATURE

register_symbol_dimensions({
    "q_V": POWER_DENSITY,
    r"q_{V,provided}": POWER_DENSITY,
    r"\Delta T_{\mathrm{peak}}": TEMPERATURE,
})
