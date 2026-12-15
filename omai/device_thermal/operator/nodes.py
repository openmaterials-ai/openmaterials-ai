"""Nodes of the device-thermal domain.

  Node                                                 quantity tag                  dimension      tier
  ---------------------------------------------------  ----------------------------  -------------  --------------
  VolumetricHeatSource                                 volumetric_heat_source        POWER_DENSITY  Sources
  DevicePeakTemperatureRise[transport_model=fourier]   device_peak_temperature_rise  TEMPERATURE    Device thermal

The rise carries the physical model as a label, as the thermal conductivity
routes do. A measured rise, or one from a ballistic-diffusive solver, belongs
on a neutral DevicePeakTemperatureRise, added with its first producer. The
neutral node shares the tag, and adding it does not change this node's uid.
"""
from __future__ import annotations

from omai.operator.dimensions import POWER_DENSITY, TEMPERATURE
from omai.operator.space import Field, ObservableSpace, Space

VOLUMETRIC_HEAT_SOURCE = ObservableSpace(
    name="VolumetricHeatSource",
    fields=(Field("q_V", POWER_DENSITY, indices=()),),
    tier="Sources",
    description=(
        "Heat generated per unit volume in one region of a device, the source "
        "term q_V of the heat equation. Dimension POWER_DENSITY (1,-1,-3,0,0,0,0) "
        "= W/m^3. A device has one value per heated region, and its geometry "
        "rides in conditions. Given as an input here. A Joule-heating or "
        "optical-absorption edge may produce it."
    ),
)

DEVICE_PEAK_TEMPERATURE_RISE_FOURIER = ObservableSpace(
    name="DevicePeakTemperatureRise[transport_model=fourier]",
    fields=(Field("dT_peak", TEMPERATURE, indices=()),),
    labels={"transport_model": "fourier"},
    tier="Device thermal",
    description=(
        "Steady-state peak temperature rise of a device over its heat sink, "
        "max T over the device minus T_sink, in K, from Fourier heat conduction: "
        "conductivities independent of temperature, no convection or radiation, "
        "and a temperature jump across each interface whose heat flux is G "
        "times the jump. With every heat "
        "source on, one face of the device is held at T_sink and no heat leaves "
        "the others. The device file (its regions, their conductivities, the "
        "interfaces and the heat sources) is a condition of every value, as is "
        "the sink face. The problem is linear, so the rise does not depend on "
        "T_sink, which is recorded as a condition only. Fourier conduction fails "
        "for layers or heat sources smaller than the phonon mean free path, "
        "where a ballistic-diffusive model usually gives a larger rise."
    ),
)

NODES: tuple[Space, ...] = (VOLUMETRIC_HEAT_SOURCE, DEVICE_PEAK_TEMPERATURE_RISE_FOURIER)
