"""Formula symbols of the device-thermal nodes (\\kappa and G_{int} are registered elsewhere)."""
from __future__ import annotations

from omai.operator.vocabulary import register_space_symbols

register_space_symbols({
    "VolumetricHeatSource": {"q_V", r"q_{V,provided}"},
    "DevicePeakTemperatureRise[transport_model=fourier]": {r"\Delta T_{\mathrm{peak}}"},
})
