r"""Edges of the device-thermal domain.

  provide_volumetric_heat_source : () -> VolumetricHeatSource
  solve_steady_heat_conduction[transport_model=fourier]
      : (ThermalConductivity, InterfaceConductance, VolumetricHeatSource)
        -> DevicePeakTemperatureRise[transport_model=fourier]

The solve is a boundary-value problem, so its formula is an opaque function of
its inputs and the edge is not sympy-executable: the representation executor
raises ExternalSolveRequired and omai.external_solve carries the request. The
PDE and its boundary conditions are in the description.
"""
from __future__ import annotations

import sympy as sp

from omai.composites.operator.nodes import INTERFACE_CONDUCTANCE_NODE
from omai.device_thermal.operator.nodes import (
    DEVICE_PEAK_TEMPERATURE_RISE_FOURIER,
    VOLUMETRIC_HEAT_SOURCE,
)
from omai.operator.dimensions import POWER_DENSITY
from omai.operator.operator import Operator, Parameter
from omai.thermal_transport.operator.nodes import THERMAL_CONDUCTIVITY

_q_V = sp.Symbol("q_V")
_q_V_provided = sp.Symbol(r"q_{V,provided}")
_dT_peak = sp.Symbol(r"\Delta T_{\mathrm{peak}}")
_kappa = sp.IndexedBase(r"\kappa")
_G_int = sp.Symbol("G_{int}", positive=True)
_heat_fn = sp.Function(r"F_{\mathrm{heat}}")

provide_volumetric_heat_source = Operator(
    name="provide_volumetric_heat_source",
    inputs=(),
    outputs=(VOLUMETRIC_HEAT_SOURCE,),
    parameters=(Parameter("volumetric_heat_source", POWER_DENSITY),),
    formula=sp.Eq(_q_V, _q_V_provided),
    description="Source: the heat a region of a device generates per unit volume.",
)

solve_steady_heat_conduction_fourier = Operator(
    name="solve_steady_heat_conduction[transport_model=fourier]",
    inputs=(THERMAL_CONDUCTIVITY, INTERFACE_CONDUCTANCE_NODE, VOLUMETRIC_HEAT_SOURCE),
    outputs=(DEVICE_PEAK_TEMPERATURE_RISE_FOURIER,),
    schemes={"transport_model": "fourier"},
    formula=sp.Eq(_dT_peak, _heat_fn(_kappa, _G_int, _q_V)),
    is_executable_in_sympy_override=False,
    description=(
        "Steady Fourier heat conduction in a device: div(kappa grad T) + q_V = 0 "
        "in every region, T = T_sink on the sink face, zero normal heat flux on "
        "every other face, and across each interface a heat flux G_int times the "
        "temperature jump. The rise is Delta T_peak = max T - T_sink. Each region "
        "has its own conductivity (scalar, or diagonal along x, y and z) and at "
        "least one region has a heat source. There are 0 or more interfaces. "
        "Conductivities do not depend on temperature, so the problem is linear "
        "and the rise does not depend on T_sink. No convection or radiation. "
        "Fourier conduction holds where layers and heat sources are larger than "
        "the phonon mean free path. The device file and the sink face are conditions of every "
        "value. Not sympy-executable: a boundary-value solve, for example by "
        "finite elements, evaluates it."
    ),
)

EDGES: tuple[Operator, ...] = (provide_volumetric_heat_source, solve_steady_heat_conduction_fourier)
