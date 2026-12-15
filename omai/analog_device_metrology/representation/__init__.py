"""Per-code adapter specs for the analog-device-metrology domain.

  * `ngspice`: the circuit simulator on ConductanceState (a device's I/V at
    its operating point), DotProductError (an array read solved as a circuit),
    and ProgrammingPulseEnergy (transient dissipative pulse energy and
    crossing-aware compliance overshoot separated from capacitive 0.5 C V^2).
  * `qe`: Quantum ESPRESSO pp.x (plot_num=11) + average.x on WorkFunction.

build_codes discovers every SpaceRepresentationSpec module-level object in
this package."""
