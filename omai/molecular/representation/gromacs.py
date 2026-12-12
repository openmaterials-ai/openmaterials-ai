r"""GROMACS (classical molecular dynamics) adapter specs.

Anchored in ``scans/gromacs.json`` (primary source: ``gromacs/gromacs`` release
``v2026.4``, commit ``6c69f720aa7378fddfee67f99d51aff21ccfb0a2``,
LGPL-2.1-or-later per ``CITATION.cff``, ``COPYING``, and
``src/programs/gmx.cpp`` headers). Reuses eight existing map nodes across
Sources, Ground state, Molecular dynamics, and Mechanics with zero new nodes
and zero map identity churn:

  operator Space           GROMACS CLI / artifact                       native -> served
  -----------------------  -------------------------------------------  -------------------------------------
  Potential                gmx grompp (.top/.itp + .mdp -> .tpr)        force-field topology
  TotalEnergy              gmx energy 'Potential'                       kJ/mol -> eV
  Temperature              gmx energy 'Temperature' (.edr)              K -> kelvin
  Pressure                 gmx energy 'Pressure' (.edr)                 bar -> GPa
  MassDensity              gmx energy 'Density' (.edr, dynamic box)     kg/m^3 -> kg_per_m3
  Trajectory               gmx mdrun -x traj.xtc / -o traj.trr          nm, ps (HiddenSpace)
  MeanSquaredDisplacement  gmx msd -f traj.xtc -s topol.tpr -sel <grp>  nm^2 (ObservableSpace, unit none)
  VelocityAutocorrelation  gmx velacc -f traj.trr -s topol.tpr          normalized C(t)/C(0) (ObservableSpace)

Unit traps pinned by this module:
  * GROMACS internal units are nm, ps, kJ/mol, bar, K, and kg/m^3.
  * 1 eV = 96.48533212331 kJ/mol (exact SI constants, rounded).
  * 1 GPa = 1e4 bar, 1 nm^2 = 100 A^2, and 1 g/cm^3 = 1000 kg/m^3.
  * TotalEnergy maps to the GROMACS 'Potential' term only. GROMACS
    'Total Energy' adds kinetic energy and is not this node.
  * TotalEnergy is extensive per simulation cell on a classical force-field
    zero. Never subtract it against periodic DFT, molecular all-electron DFT,
    or MLIP zeros.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.nodes import TOTAL_ENERGY
from omai.materials.operator.shared_primitives import POTENTIAL
from omai.mechanics.operator.nodes import MASS_DENSITY_STATE, PRESSURE
from omai.representation.adapter import SpaceRepresentationSpec
from omai.thermal_transport.operator.nodes import (
    MEAN_SQUARED_DISPLACEMENT,
    TEMPERATURE_STATE,
    TRAJECTORY,
    VELOCITY_AUTOCORRELATION,
)


GROMACS_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="gromacs",
    code_api={
        "potential": "gmx grompp -f md.mdp -c conf.gro -p topol.top -o topol.tpr (compiled classical force-field topology)",
    },
    notes=(
        "Compiled classical force-field topology (.top/.itp + .mdp -> .tpr via "
        "gmx grompp). Provenance MUST record the force field family (for example "
        "OPLS-AA, CHARMM36, AMBER, or Lennard-Jones parameters), water model, "
        "cutoffs, and electrostatics scheme (PME vs plain cutoff)."
    ),
)


GROMACS_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="gromacs",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "gmx energy -f ener.edr ('Potential', kJ/mol per cell, served in eV)",
    },
    notes=(
        "Per-simulation-cell classical potential energy read from ener.edr via "
        "gmx energy selecting 'Potential' only. GROMACS 'Total Energy' includes "
        "the kinetic energy and is not this node. Native unit is kJ/mol per cell "
        "(1 eV = 96.48533212331 kJ/mol from exact SI constants, rounded) and the "
        "value is served in eV. Extensive on a classical force-field zero. Never "
        "subtract it against DFT or MLIP total energies."
    ),
)


GROMACS_TEMPERATURE = SpaceRepresentationSpec(
    space=TEMPERATURE_STATE,
    representation_name="gromacs",
    observable_units={"temperature": "kelvin"},
    code_api={
        "temperature": "gmx energy -f ener.edr ('Temperature', K)",
    },
    notes=(
        "Instantaneous and ensemble-averaged kinetic temperature (K) recorded in "
        "ener.edr by gmx mdrun (with constraint and COM degrees of freedom removed "
        "by GROMACS). Record thermostat (v-rescale, Nose-Hoover) and tau-t in provenance."
    ),
)


GROMACS_PRESSURE = SpaceRepresentationSpec(
    space=PRESSURE,
    representation_name="gromacs",
    observable_units={"P": "GPa"},
    code_api={
        "P": "gmx energy -f ener.edr ('Pressure', native bar, served in GPa via 1 GPa = 1e4 bar)",
    },
    notes=(
        "Instantaneous scalar pressure (kinetic plus virial, with the dispersion "
        "correction when DispCorr is on), positive under compression. Its time "
        "average is the observable. Native unit is bar, served in GPa "
        "(1 GPa = 1e4 bar). Record barostat (C-rescale or Parrinello-Rahman) and "
        "compressibility when running NPT."
    ),
)


GROMACS_MASS_DENSITY = SpaceRepresentationSpec(
    space=MASS_DENSITY_STATE,
    representation_name="gromacs",
    observable_units={"rho": "kg_per_m3"},
    code_api={
        "rho": "gmx energy -f ener.edr ('Density', kg/m^3, written only with pcoupl != no or deform)",
    },
    notes=(
        "Total box mass divided by instantaneous box volume from ener.edr "
        "('Density'), written only when the box is dynamic (pcoupl != no in NPT, "
        "TPI, or deform). Native unit is kg/m^3, served as kg_per_m3 (the map's "
        "canonical unit is g/cm^3, 1 g/cm^3 = 1000 kg/m^3)."
    ),
)


GROMACS_TRAJECTORY = SpaceRepresentationSpec(
    space=TRAJECTORY,
    representation_name="gromacs",
    code_api={
        "r": "gmx mdrun -x traj.xtc (nstxout-compressed > 0) / -o traj.trr (nstxout > 0), positions in nm, time axis in ps",
        "v": "gmx mdrun -o traj.trr (velocities in nm/ps when nstvout > 0)",
    },
    notes=(
        "Classical MD trajectory written by gmx mdrun on GPU or CPU. Compressed "
        ".xtc files store positions in nm when nstxout-compressed > 0. Full-"
        "precision .trr files store positions when nstxout > 0 and velocities in "
        "nm/ps when nstvout > 0. HiddenSpace under the md_ensemble_noise gauge."
    ),
)


GROMACS_MEAN_SQUARED_DISPLACEMENT = SpaceRepresentationSpec(
    space=MEAN_SQUARED_DISPLACEMENT,
    representation_name="gromacs",
    code_api={
        "M": "gmx msd -f traj.xtc -s topol.tpr -sel <group> -o msd.xvg (nm^2 vs ps, 1 nm^2 = 100 A^2)",
    },
    notes=(
        "Mean squared displacement curve computed via gmx msd (native nm^2 vs ps). "
        "gmx msd removes PBC jumps between successive frames itself, so frames "
        "must be spaced closely enough that no atom moves half a box between them. "
        "ObservableSpace contraction of Trajectory (unit left none here, matching "
        "lammps and gpumd). Linear-regime Einstein slope yields the self-diffusion "
        "coefficient."
    ),
)


GROMACS_VELOCITY_AUTOCORRELATION = SpaceRepresentationSpec(
    space=VELOCITY_AUTOCORRELATION,
    representation_name="gromacs",
    code_api={
        "Cv": "gmx velacc -f traj.trr -s topol.tpr -nonormalize -o vac.xvg (nm^2/ps^2, unnormalized. Without -nonormalize the output is C(t)/C(0).)",
    },
    notes=(
        "Velocity autocorrelation function computed from full-precision velocity "
        "frames (nstvout > 0) in traj.trr via gmx velacc. Normalized C(t)/C(0), "
        "dimensionless by default. With -nonormalize the unit is nm^2/ps^2. "
        "ObservableSpace contraction of Trajectory (unit left none here, matching "
        "lammps and gpumd)."
    ),
)
