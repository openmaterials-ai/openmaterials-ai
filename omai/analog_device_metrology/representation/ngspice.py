"""ngspice adapter specs for the analog-device-metrology domain (representation ngspice).

ngspice (https://ngspice.sourceforge.io, release ngspice-47) is the open
source SPICE circuit simulator: Berkeley SPICE3f5 with XSPICE code models,
the KLU sparse solver and OSDI for compiled Verilog-A device models. It solves
the network a netlist describes (the operating point, DC sweeps, transients,
small-signal AC and noise) for whatever device models the netlist carries.
The facts below are read from the ngspice-47 user's manual and sources.

  operator Space          ngspice output                                       unit
  ----------------------  ---------------------------------------------------  -------------
  ConductanceState        .op: branch current of the read source over V_read   siemens
  DotProductError         .op per input pattern: the readout node voltages,    dimensionless
                          reduced against the ideal products
  ProgrammingPulseEnergy  .tran: time integral of I_cell(t) * V_cell(t) dt     joule
                          (dissipative core energy and crossing-aware
                          compliance overshoot, separated from Delta(0.5 C V^2))

Conventions this module pins down:

  * The device physics is the netlist's, not ngspice's: a compact model as a
    .subckt, a behavioural B source, an XSPICE code model or an OSDI library
    compiled from Verilog-A. A value on either node is the value of that model
    in that circuit, and the model's identity rides in instance conditions.
  * ngspice reports the current of a voltage source as positive when it flows
    into the source's positive terminal, so a source driving a load reads a
    negative current: the device current is -i(vread).
  * Output precision: print and wrdata write numdgt digits after the decimal
    point (defaults 6 and 8). A reduction that subtracts nearly equal outputs
    sets numdgt=15.
  * The default matrix solver is Sparse 1.3; option klu selects KLU, which
    does not support small-signal noise analysis.

Not mapped: ConductanceWindow, StateCoefficientOfVariation and
ConductanceDriftExponent are ratios or fits over several programmed states
or reads, which the caller forms from ConductanceState values; ngspice has no
programming dynamics of its own beyond what the device model integrates.
"""

from __future__ import annotations

from types import MappingProxyType

from omai.analog_device_metrology.operator.nodes import (
    CONDUCTANCE_STATE,
    DOT_PRODUCT_ERROR,
    PROGRAMMING_PULSE_ENERGY,
)
from omai.representation.adapter import SpaceRepresentationSpec

# Structured source of truth for ngspice-47 transient pulse-energy conventions.
NGSPICE_PULSE_CONVENTIONS = MappingProxyType({
    "ngspice_release": "47",
    "core_voltage_expr": "V(core, 0)",
    "forward_probe": "Vsense drive core 0",
    "forward_probe_current_sign": +1,
    "reversed_probe": "Vsense core drive 0",
    "reversed_probe_current_sign": -1,
    "overshoot_excess_expr": "(|I_cell(t)| - I_comp) * |V_cell(t)|",
    "capacitive_energy_expr": "Delta E_cap = 0.5 * C * (V(t1)^2 - V(t0)^2)",
})

NGSPICE_CONDUCTANCE_STATE = SpaceRepresentationSpec(
    space=CONDUCTANCE_STATE,
    representation_name="ngspice",
    observable_units={"G_c": "siemens"},
    code_api={"G_c": ".op with a DC source vread at the read bias across the device; "
                     "G = -i(vread) / V_read (wrdata, or let g = -i(vread) / V_read before print: "
                     "print drops one digit of a negative number)"},
    notes=(
        "The chord conductance I/V of one device at its operating point: an "
        "operating-point analysis (.op) with a DC voltage source at the read "
        "bias across the two terminals, or across drain and source with the gate "
        "biased, and the device current read from the source branch, -i(vread) "
        "in ngspice's sign convention, divided by V_read. -i(vread) is the device "
        "current when vread's + node is on the device side and its branch "
        "carries only the device; for a memtransistor vread sits on the drain, "
        "so gate leakage stays out of the drain current. Not the small-signal "
        "dI/dV, which a central difference of two .op runs or the device's own "
        "operating-point parameters give. Read bias, gate bias, temperature "
        "(.temp or option temp) and the device state (a model parameter or an "
        "internal state node of the model) ride in instance conditions with the "
        "model's identity. The value is the device model's prediction; ngspice "
        "only solves the circuit around it."
    ),
)

NGSPICE_DOT_PRODUCT_ERROR = SpaceRepresentationSpec(
    space=DOT_PRODUCT_ERROR,
    representation_name="ngspice",
    observable_units={"eps_dot": "dimensionless"},
    code_api={"eps_dot": ".op of the array netlist per input pattern (alter or a .control "
                         "loop), wrdata of the readout node voltages at numdgt=15"},
    notes=(
        "The array read solved as a circuit: a netlist of the programmed cells, "
        "the row and column wire resistances, the input drivers and the column "
        "readout (a transimpedance amplifier per column, its op-amp as a "
        "macromodel with finite gain, offset and bias current where the netlist "
        "states them). One .op per input pattern, the pattern applied by alter "
        "or a .control loop in one session, gives each column's output voltage; "
        "a transient gives the settling. The default solver is Sparse 1.3; option "
        "klu selects KLU, under which noise analysis is not available. The output in weight units, through "
        "the caller's weight-to-conductance mapping and the readout gain, minus "
        "the ideal product W x, is the per-pattern error; its root mean square "
        "over patterns (and over programmed arrays when the netlist samples the "
        "programming error, for example with agauss parameters and one run per "
        "array), divided by the range of the ideal outputs over the inputs, is "
        "the node's value. ngspice resolves what the circuit contains: wire IR "
        "drop, sneak currents through unselected cells, the nonlinear I-V of the "
        "device model, readout gain error and offset. The mapping, the input "
        "distribution and the ideal products are the caller's and ride in "
        "instance conditions with the error sources the netlist includes. For "
        "the architecture propagate_programming_error states, with linear cells, "
        "ideal wires and readout and programming error as the only source, the "
        "sampled value converges to that edge's closed form when that error is "
        "relative, level-independent and independent per cell, as agauss(G_i, "
        "c*G_i, 1) draws it; for large c a Gaussian draw can go negative."
    ),
)

NGSPICE_PROGRAMMING_PULSE_ENERGY = SpaceRepresentationSpec(
    space=PROGRAMMING_PULSE_ENERGY,
    representation_name="ngspice",
    observable_units={"E_pulse": "joule"},
    code_api={
        "E_pulse": (
            ".tran with bounded TMAX and numdgt=15: E_diss = integral_{t0}^{t1} "
            "I_cell(t) * V_cell(t) dt via wrdata or meas tran integ on the "
            "resistive core branch obeying passive sign convention "
            "(for Vsense drive core 0 with core between core and 0, "
            "V_cell = V(core, 0) and I_cell = +i(vsense); for reversed "
            "Vsense core drive 0, I_cell = -i(vsense); shunt C on drive "
            "outside probe), with crossing-aware compliance overshoot "
            "E_excess separated from stored capacitive energy Delta(0.5 C V^2) "
            "(joule)"
        ),
    },
    notes=(
        "Dissipative electrical energy per programming pulse in joules from "
        "an ngspice transient simulation (.tran with TMAX small enough to "
        "resolve pulse edges and state-switching transitions, wrdata at "
        "numdgt=15 or meas tran integ): E_diss = integral_{t0}^{t1} "
        "I_cell(t) * V_cell(t) dt. PASSIVE SIGN CONVENTION AND PROBE NODE "
        "ORDER (ngspice-47 manual): ngspice defines positive source current "
        "from the first node through the source to the second node. With the "
        "resistive device core connected between node core and ground (0) so "
        "V_cell(t) = V(core, 0), and any shunt or parasitic capacitance "
        "C_shunt attached at node drive strictly OUTSIDE the sense probe, a "
        "zero-volt series probe wired as 'Vsense drive core 0' carries core-"
        "entering current I_cell(t) = +i(vsense) (giving positive power "
        "V(core, 0) * i(vsense) >= 0 for a passive core); only when the sense "
        "terminals are reversed ('Vsense core drive 0', first node on the "
        "core side) is core-entering current I_cell(t) = -i(vsense). Never "
        "apply a sign to i(vsense) without fixing the exact sense-source "
        "terminal order and voltage reference. Keeping C_shunt outside the "
        "probe separates core dissipation E_diss from reversible capacitive "
        "stored-energy change Delta E_cap = 0.5 * C * (V(t1)^2 - V(t0)^2) "
        "(stored energy 0.5 * C * V^2 at voltage V, returning to zero net "
        "reactive energy over a closed cycle V(t1) = V(t0); external driver "
        "loss depends on driver impedance and ramp/recovery waveform, "
        "reaching C * V^2 only in the resistive step-charge/discharge limit "
        "and not in general for finite ramps or energy-recovery circuits). "
        "Under compliance-limited switching (current clamp I_comp), report "
        "compliance-overshoot excess energy E_excess = integral_{|I_cell(t)| > "
        "I_comp} (|I_cell(t)| - I_comp) * |V_cell(t)| dt by splitting each "
        "signed linear time step at both compliance thresholds I = +/- I_comp "
        "and all relevant zero crossings (I = 0, V = 0) and integrating both "
        "E_diss and E_excess consistently with exact polynomial / Simpson "
        "quadrature on each subinterval; for a passive core (I_cell * V_cell "
        ">= 0), this guarantees bipolar SET/RESET consistency and "
        "0 <= E_excess <= E_diss without coarse-step smearing. Pulse "
        "amplitude, width, rise/fall times, compliance current, parasitic "
        "capacitance, pre/post device states, temperature, and compact-model "
        "identity ride in instance conditions."
    ),
)
