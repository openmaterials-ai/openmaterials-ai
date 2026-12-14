"""The device-thermal Domain descriptor."""
from __future__ import annotations

from omai.device_thermal import representation as dt_rep
from omai.device_thermal.operator import EDGES, NODES
from omai.map_data import Domain

SYMBOLS: dict[str, str] = {
    "VolumetricHeatSource": "q_V",
    "DevicePeakTemperatureRise[transport_model=fourier]": r"\Delta T_{\mathrm{peak}}",
}

DEVICE_THERMAL = Domain(
    name="device_thermal",
    nodes=NODES,
    edges=EDGES,
    symbols=SYMBOLS,
    param_promotions=(),
    tiers=(
        (
            "Device thermal",
            "Steady heat conduction in a device built from regions of given "
            "conductivity, joined by interfaces of given conductance and held at "
            "a heat sink: the peak temperature rise over the sink.",
        ),
    ),
    representation_package=dt_rep,
)
