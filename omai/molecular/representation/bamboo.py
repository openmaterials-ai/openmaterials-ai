r"""BAMBOO (ByteDance AI Molecular Simulation Booster) adapter specs.

Anchored in ``scans/bamboo.json`` (primary source: ``bytedance/bamboo``
master at commit ``386ac0f256ebd7fea2af83d04e0cf8a48e8ce1a9`` of 2026-03-24,
which carries the 2025.05 release and adds its two checkpoints, licensed
GPL-2.0-or-later per the source headers). Reuses five existing map nodes
across Sources, Mechanics, Molecular dynamics, and Diffusion with zero new
nodes and no new map identities:

  operator Space        BAMBOO + LAMMPS anchor                                           native -> served
  --------------------  ---------------------------------------------------------------  --------------------
  Potential             pair_style bamboo + pair_coeff <ckpt.pt> H LI C O F P            opaque (TorchScript)
  Structure             LAMMPS data file (benchmark/in.data, units real, atom_style full) Angstrom (opaque)
  MassDensity           LAMMPS thermo 'density' column under NPT (benchmark/in.lammps)   g/cm^3 -> g/cm^3
  MeanPotentialEnergy   mean of thermo 'pe' over NVT production rows / N_atoms           kcal/mol -> eV/atom
  Diffusivity           Einstein slope of MSD from dump_nvt.lammpstrj (xu yu zu)         A^2/fs -> cm^2/s

Convention traps pinned by this module:
  * benchmark/in.lammps runs in LAMMPS units real: lengths in Angstrom, time
    in fs, energies in kcal/mol (1 kcal/mol = 0.043364104241800934 eV, CODATA
    2018 thermochemical calorie, matching 1 eV = 23.060547830619 kcal/mol in
    omai/molecular/operator/nodes.py), density in g/cm^3, and pressure in atm.
  * In-repo checkpoints (benchmark/paper_new_disp.pt, benchmark/paper.pt, and
    benchmark/benchmark.pt) carry no per-file notice. README.md:320 states
    GPL v2 for the project. Record the checkpoint filename, SHA-256 digest,
    all four pair_style bamboo arguments, kspace_style settings, and LAMMPS
    version in provenance.
  * pair_style bamboo requires a CUDA GPU and LAMMPS Kokkos mode
    (PairBAMBOO::compute aborts with "Pair style BAMBOO NON-KOKKOS mode is not
    supported", pair/src/pair_bamboo.cpp:59-77,291-294), atom IDs
    (atom->tag_enable), and newton pair off, and reads g_ewald from kspace
    when active (pair/src/pair_bamboo.cpp:104-123). pair_coeff takes
    <ckpt.pt> <elements...> without wildcards (pair/src/pair_bamboo.cpp:200,243).
  * MeanPotentialEnergy averages equilibrated NVT production thermo pe rows
    (NN + electronegativity + damped/erfc real-space Coulomb + dispersion +
    PPPM k-space and self terms). Because pair_bamboo*.cpp does not call
    force->kspace->qsum_qsq(), the PPPM self term stays frozen at each run's
    initial sum of q^2 (src/KOKKOS/pppm_kokkos.cpp:199,558-560,639 in LAMMPS
    stable_2Aug2023_update3).
"""

from __future__ import annotations

from omai.dft_ground_state.operator.nodes import STRUCTURE
from omai.materials.operator.nodes import DIFFUSIVITY_STATE
from omai.materials.operator.shared_primitives import POTENTIAL
from omai.mechanics.operator.nodes import MASS_DENSITY_STATE
from omai.representation.adapter import SpaceRepresentationSpec
from omai.thermal_transport.operator.nodes import MEAN_POTENTIAL_ENERGY


BAMBOO_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="bamboo",
    code_api={
        "potential": "LAMMPS pair_style bamboo <rcut_net> <rcut_coul> <rcut_disp> [edge_mode] + pair_coeff <ckpt.pt> <elements...> (pair/src/pair_bamboo.cpp:146-243)",
    },
    notes=(
        "Graph equivariant transformer MLFF with neural charges and inference-time "
        "dispersion compiled as a TorchScript module loaded by pair_style bamboo "
        "in LAMMPS (pair/src/pair_bamboo.cpp:146-243). benchmark/paper_new_disp.pt "
        "adds a DFT-D3(CSO)-form dispersion with a4 = 7.75 (models/modules/dftd3/dftd3.py), "
        "which relies on the LAMMPS rcut_disp cutoff, whereas earlier checkpoints such as "
        "benchmark/benchmark.pt use geometry-independent element-wise dispersion. "
        "pair_coeff takes no * * wildcard (pair/src/pair_bamboo.cpp:200), and execution "
        "requires a CUDA GPU with LAMMPS Kokkos mode (pair/src/pair_bamboo.cpp:59-77,291-294). "
        "Provenance must record the checkpoint filename and SHA-256 digest, all four "
        "pair_style bamboo arguments (rcut_net, rcut_coul, rcut_disp, and edge_mode, which "
        "defaults to 1 when omitted, with rcut_net matching the checkpoint training cutoff, "
        "5.0 A in configs/train_config/config.json), kspace_style with its accuracy and mesh "
        "(or none, in which case g_ewald = 0 and Coulomb is truncated at rcut_coul, "
        "pair/src/pair_bamboo.cpp:117-123 and models/bamboo_base.py:112-119), and the LAMMPS "
        "version (upstream tests stable_2Aug2023_update3)."
    ),
)


BAMBOO_STRUCTURE = SpaceRepresentationSpec(
    space=STRUCTURE,
    representation_name="bamboo",
    code_api={
        "structure": "LAMMPS read_data <box.data> (atom_style full, units real, Angstrom, benchmark/in.data)",
    },
    notes=(
        "Periodic liquid electrolyte simulation box stored in LAMMPS data format "
        "(atom_style full, benchmark/in.data) with Angstrom coordinates, atomic "
        "masses, molecule IDs, and initial partial charges (replaced by the "
        "model's neural charges at the first step)."
    ),
)


BAMBOO_MASS_DENSITY = SpaceRepresentationSpec(
    space=MASS_DENSITY_STATE,
    representation_name="bamboo",
    observable_units={"rho": "gram_per_cm3"},
    code_api={
        "rho": "LAMMPS thermo 'density' column equilibrated under NPT (benchmark/in.lammps), g/cm^3",
    },
    notes=(
        "Equilibrated liquid electrolyte mass density from the LAMMPS NPT "
        "thermo 'density' column in g/cm^3 (identical to g/mL reported in the "
        "BAMBOO README benchmark table), matching the map's canonical g/cm^3 unit. "
        "Record the barostat pressure and damping as conditions (benchmark/in.lammps:33 "
        "uses iso 0 0 1000, 0 atm rather than 1 atm) and whether the checkpoint "
        "underwent experimental-density alignment or the a4 = 7.75 dispersion "
        "adjustment (README.md:14), because an aligned checkpoint's density is "
        "partly a fit input rather than a pure prediction."
    ),
)


BAMBOO_MEAN_POTENTIAL_ENERGY = SpaceRepresentationSpec(
    space=MEAN_POTENTIAL_ENERGY,
    representation_name="bamboo",
    observable_units={"U_bar": "ev_per_atom"},
    code_api={
        "U_bar": "mean of LAMMPS thermo 'pe' over the NVT production rows of log.lammps (second run block, after discarding minimize and equilibration rows) divided by N_atoms under units real (kcal/mol * 0.043364104241800934 / N, CODATA 2018), served in eV/atom",
    },
    notes=(
        "Time-averaged potential energy per atom over the equilibrated NVT "
        "production block of log.lammps, dropping minimize and NPT equilibration "
        "rows. Note that benchmark/in.lammps starts NVT from the final NPT box "
        "rather than the mean NPT cell. LAMMPS units real prints total potential "
        "energy pe = evdwl + ecoul + elong in kcal/mol (1 kcal/mol = "
        "0.043364104241800934 eV, CODATA 2018 thermochemical calorie), divided by "
        "N_atoms and served in eV/atom. Here pe sums the neural-network short-range "
        "energy, electronegativity (charge-equilibration) term, damped and "
        "erfc-screened real-space Coulomb energy, inference-time dispersion energy "
        "(DFT-D3(CSO)-form with a4 = 7.75 for paper_new_disp.pt), and PPPM "
        "reciprocal-space plus self terms evaluated on the neural charges written "
        "into atom->q each step (models/bamboo_base.py:331, "
        "pair/src/pair_bamboo_kokkos.cpp:434-435,444,459-462). Because "
        "pair_bamboo*.cpp does not call force->kspace->qsum_qsq(), elong retains a "
        "PPPM self term -qqrd2e * g_ewald * qsqsum / sqrt(pi) frozen at the "
        "initial sum of q^2 of each run block (src/KOKKOS/pppm_kokkos.cpp:199,"
        "558-560,639 in LAMMPS stable_2Aug2023_update3), so mean pe depends on run "
        "segmentation. Record the run segmentation and kspace_style settings as "
        "conditions. Note also the charge-response force approximation: NN and "
        "dispersion forces are exact gradients (models/bamboo_base.py:311-316), "
        "whereas Coulomb and PPPM forces use fixed charges and the electronegativity "
        "term has no explicit force (models/bamboo_base.py:110-121), with dq/dR "
        "pushed toward zero only via the qeq_force training penalty "
        "(models/bamboo_base.py:250-258), so the sampled distribution is not "
        "strictly exp(-pe / (k_B T))."
    ),
)


BAMBOO_DIFFUSIVITY = SpaceRepresentationSpec(
    space=DIFFUSIVITY_STATE,
    representation_name="bamboo",
    observable_units={"D": "cm^2/s"},
    code_api={
        "D": "Einstein linear slope (1/6) d(MSD)/dt from unwrapped NVT coordinates xu yu zu in dump_nvt.lammpstrj (benchmark/in.lammps) or LAMMPS compute msd (A^2/fs * 0.1), served in cm^2/s",
    },
    notes=(
        "Self-diffusion coefficient D from the diffusive-regime linear slope of "
        "mean squared displacement MSD(t) = 6 D t computed from unwrapped NVT "
        "coordinates (xu yu zu dumped in benchmark/in.lammps dump_nvt.lammpstrj, "
        "or an added LAMMPS compute msd) after NPT density equilibration "
        "(1 A^2/fs = 0.1 cm^2/s). Because an electrolyte has a distinct D per "
        "species (for example Li+, PF6-, and each solvent), provenance must record "
        "the species or molecule center-of-mass group, removal of center-of-mass "
        "drift (compute msd com yes), the periodic box length (for finite-size "
        "hydrodynamic corrections such as Yeh and Hummer 2004, as benchmark/in.data "
        "is a 35.9 A box), and the thermostat settings (benchmark/in.lammps:43 uses "
        "Nose-Hoover with Tdamp = 10 fs, 10 timesteps)."
    ),
)
