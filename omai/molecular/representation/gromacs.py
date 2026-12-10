r"""GROMACS (classical molecular dynamics with native CUDA acceleration) adapter specs.

Anchored in ``scans/gromacs.json`` (primary source: ``gromacs/gromacs`` release
``v2026.4``, commit ``6c69f720aa7378fddfee67f99d51aff21ccfb0a2``,
LGPL-2.1-or-later per ``COPYING`` and ``src/programs/gmx.cpp`` headers). Reuses
eight existing map nodes across Sources, Ground state, Molecular dynamics, and
Mechanics with zero new nodes and zero map identity churn:

  operator Space           GROMACS CLI / artifact                    native -> served
  -----------------------  ----------------------------------------  --------------------
  Potential                gmx grompp (.top/.itp + .mdp -> .tpr)     force-field topology
  TotalEnergy              gmx energy 'Total Energy' / 'Potential'   kJ/mol -> eV
  Temperature              gmx energy 'Temperature' (.edr)           K -> kelvin
  Pressure                 gmx energy 'Pressure' (.edr)              bar -> GPa
  MassDensity              gmx energy 'Density' (.edr)               kg/m^3 -> kg_per_m3
  Trajectory               gmx mdrun -x traj.xtc / -o traj.trr       nm, ps
  MeanSquaredDisplacement  gmx msd -f traj.xtc -s topol.tpr          nm^2 (HiddenSpace)
  VelocityAutocorrelation  gmx velacc -f traj.trr -s topol.tpr       nm^2/ps^2 (HiddenSpace)

Unit traps pinned by this module:
  * GROMACS internal units are nm, ps, kJ/mol, bar, K, kg/m^3.
  * 1 eV = 96.48533212331 kJ/mol (CODATA exact); 1 GPa = 1e4 bar; 1 nm^2 = 100 A^2.
  * TotalEnergy is extensive per simulation cell on a classical force-field zero;
    never subtract against periodic DFT, molecular all-electron DFT, or MLIP zeros.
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
        "E_tot": "gmx energy -f ener.edr ('Total Energy' / 'Potential', kJ/mol per cell; served in eV)",
    },
    notes=(
        "Per-simulation-cell classical force-field energy read from ener.edr via "
        "gmx energy. Native unit is kJ/mol per cell (1 eV = 96.48533212331 kJ/mol); "
        "served in eV. Extensive on a classical force-field zero; never subtract "
        "against DFT or MLIP total energies."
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
        "P": "gmx energy -f ener.edr ('Pressure', native bar; served in GPa via 1 GPa = 1e4 bar)",
    },
    notes=(
        "Virial scalar pressure trace from ener.edr ('Pressure'), positive under "
        "compression. Native unit is bar; served in GPa (1 GPa = 1e4 bar). Record "
        "barostat (C-rescale or Parrinello-Rahman) and compressibility when running NPT."
    ),
)


GROMACS_MASS_DENSITY = SpaceRepresentationSpec(
    space=MASS_DENSITY_STATE,
    representation_name="gromacs",
    observable_units={"rho": "kg_per_m3"},
    code_api={
        "rho": "gmx energy -f ener.edr ('Density', kg/m^3)",
    },
    notes=(
        "Total box mass divided by instantaneous box volume from ener.edr ('Density'), "
        "native kg/m^3 (matching the map's kg_per_m3 unit directly; 1000 kg/m^3 = 1 g/cm^3)."
    ),
)


GROMACS_TRAJECTORY = SpaceRepresentationSpec(
    space=TRAJECTORY,
    representation_name="gromacs",
    code_api={
        "r": "gmx mdrun -x traj.xtc / -o traj.trr (positions in nm, time axis in ps)",
        "v": "gmx mdrun -o traj.trr (velocities in nm/ps when nstxout-vel > 0)",
    },
    notes=(
        "Classical MD trajectory written by gmx mdrun on CUDA or CPU (.xtc compressed "
        "positions in nm; .trr full-precision positions in nm and velocities in nm/ps). "
        "HiddenSpace under md_ensemble_noise gauge."
    ),
)


GROMACS_MEAN_SQUARED_DISPLACEMENT = SpaceRepresentationSpec(
    space=MEAN_SQUARED_DISPLACEMENT,
    representation_name="gromacs",
    code_api={
        "M": "gmx msd -f traj.xtc -s topol.tpr -o msd.xvg (nm^2 vs ps; 1 nm^2 = 100 A^2)",
    },
    notes=(
        "Mean squared displacement curve computed from an unwrapped GROMACS trajectory "
        "via gmx msd (native nm^2 vs ps). HiddenSpace; linear-regime Einstein slope yields "
        "self-diffusion coefficient."
    ),
)


GROMACS_VELOCITY_AUTOCORRELATION = SpaceRepresentationSpec(
    space=VELOCITY_AUTOCORRELATION,
    representation_name="gromacs",
    code_api={
        "Cv": "gmx velacc -f traj.trr -s topol.tpr -o vac.xvg (velocity autocorrelation vs ps)",
    },
    notes=(
        "Velocity autocorrelation function computed from full-precision velocity frames "
        "in traj.trr via gmx velacc (native nm^2/ps^2 vs ps). HiddenSpace."
    ),
)
