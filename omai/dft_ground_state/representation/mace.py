r"""MACE (mace-torch) adapter specs for the DFT ground-state domain.

A MACE checkpoint IS a representation of the opaque Potential node: a
parameterized Born-Oppenheimer PES fit to DFT, wrapped as an ASE calculator.
AtomisticSkills (arXiv 2605.24002) drives it through
`src/utils/mlips/mace/mace_wrapper.py:create_calculator()`; from the single ASE
calculator the whole ground-state tier is fed:

  operator Space   MACE artifact                                       ASE API
  ---------------  --------------------------------------------------  --------------------
  Potential        the trained checkpoint (mace_mp / MACECalculator /  wrapper.create_calculator()
                   mace_off / mace_omol / mace_anicc), an ASE calc
  TotalEnergy      model energy head, eV per cell                      get_potential_energy()
  Forces           autograd -dE/dr, eV/A                               get_forces()
  Stress           autograd virial, eV/A^3, ASE Voigt 6-vector         get_stress()

A relaxation under the same calculator (ASE optimizer, FrechetCellFilter,
optional FixSymmetry) realizes relax_cubic_lattice_parameter and
relax_volume_per_atom, and the energy at the relaxed structure is recorded on
evaluate_potential_energy, the fitted-potential edge, never on the Kohn-Sham
solve_ground_state (added 2026-12-05; see the Relaxations section).

Anchored in `scans/mlip-family-atomistic-skills.json` (deep review 2026-07-09,
package-source-verified against the pip-downloaded mace_torch-0.3.16 wheel:
mace/calculators/mace.py read directly).

Convention traps this module pins down (all source-verified):

  * ASE units project-wide (base.py:643-644 explicit comment "we standardize to
    eV/A^3 across the project"): energy eV/cell, forces eV/A, stress eV/A^3.
  * Stress is tensile-positive (ASE sigma = (1/V) dU/deps), the OPPOSITE sign of
    the store's compression-positive sigma_store: the store-convention factor is
    -1 (per the atomate2-vasp scan's verified sign chain). MACE emits
    full_3x3_to_voigt_6_stress (mace.py:726).
  * ASE Voigt order (xx, yy, zz, yz, xz, xy), DIFFERENT from LAMMPS
    (xx, yy, zz, xy, xz, yz): a cross-engine agreement must renormalize order.
  * MACE forces are conservative (autograd off the energy graph,
    mace.py:610 "differentiate energy w.r.t. displacement").
  * Committee uncertainty (energy_var / forces_var) is available when
    num_models > 1 (mace.py:704-717), recorded as a deferred node candidate, NOT
    encoded here.
"""

from __future__ import annotations

from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)
from omai.dft_ground_state.operator.edges import (
    evaluate_potential_energy,
    relax_cubic_lattice_parameter,
    relax_volume_per_atom,
)
from omai.dft_ground_state.operator.nodes import (
    CUBIC_LATTICE_PARAMETER,
    FORCES,
    STRESS,
    TOTAL_ENERGY,
    VOLUME_PER_ATOM,
)
from omai.materials.operator.shared_primitives import POTENTIAL


MACE_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="mace",
    code_api={
        "potential": "src/utils/mlips/mace/mace_wrapper.py create_calculator() -> ASE Calculator (mace_mp / MACECalculator / mace_off / mace_omol / mace_anicc, mace_wrapper.py:144-242)",
    },
    notes=(
        "A MACE checkpoint IS the Potential: a parameterized Born-Oppenheimer "
        "PES fit to DFT, surfaced as an ASE calculator; the artifact is the "
        "trained model file, not a numeric unit (opaque at the operator "
        "layer, like the ase Atoms.calc Potential). MODEL PROVENANCE (the "
        "discriminant so distinct checkpoints do not false-merge): "
        "model_type='mace'; model_name is the canonical checkpoint id after "
        "alias resolution (wrapper default MACE -> MACE-MH-1; families "
        "MACE-MH-{0,1}, MACE-MP-{small,medium,large}[-0b/-0b2/-0b3], MACE-MPA-0, "
        "MACE-OMAT-0-{small,medium}, MACE-MATPES-{PBE,R2SCAN}-0, "
        "MACE-OFF23-{small,medium,large}, MACE-OMOL-extra-large, MACE-ANI-CC; "
        "mace_wrapper.py:17-50); head selects the training-data domain and "
        "therefore the functional (default 'omat_pbe' for multi-head MH models, "
        "mace_wrapper.py:203-212), a required provenance field; is_fine_tuned "
        "distinguishes foundation from fine-tuned (base.py:321). The MCP-tool "
        "default (MACE-OMAT-0-small, mace_server.py:40) differs from the wrapper "
        "class default, so an instance's model_name must be read from the actual "
        "call, not assumed. force_type is 'conservative' (forces/stress are "
        "autograd off the energy graph, mace.py:610). COMMITTEE UNCERTAINTY: a "
        "MACECalculator built from N checkpoints populates calc.results["
        "'energy_var'] and ['forces_var'] when num_models>1 (mace.py:704-717, "
        "torch.var unbiased=False), a representation-quality diagnostic on this "
        "Potential and a DEFERRED node candidate (energy_uncertainty / "
        "force_uncertainty, meV/atom, meV/A), NOT encoded here. CROSS-ENGINE: "
        "mat-lammps-md compiles the SAME checkpoint into a LAMMPS pair style "
        "(examples/mace/*.sh, *-lammps.pt), so the lammps Potential "
        "representation and this one realize the same PES via two engines: an "
        "EXPECTED_AGREE candidate on E/F/S (normalize the Voigt order, tolerate "
        "the ~1e-8 CODATA-generation difference between ASE units.GPa "
        "(CODATA-2014) and the LAMMPS constant). PROVENANCE CHAIN: mat-elasticity "
        "drives MACE via matcalc (load_wrapper -> create_calculator -> "
        "ElasticityCalc, calculate_elasticity.py:40,61,68); the committed "
        "mat-elasticity Cu instances were computed with a MACE checkpoint, "
        "recorded here in notes until a future instance-schema slice carries the "
        "(model_name, head, is_fine_tuned) tuple on the instance."
    ),
)


MACE_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="mace",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() with a MACE ASE calculator (eV per cell, base.py:635)",
    },
    notes=(
        "MACE-predicted total energy of the configuration, eV per cell "
        "(atoms.get_potential_energy(), base.py:635). Matches the map's "
        "TotalEnergy canonical (eV per simulation cell); QE grounds the same "
        "node in Ry. PER-ATOM TRAP: the raw calculator returns per-cell eV, but "
        "benchmark (run_benchmark.py:119) and stability flows divide by "
        "num_atoms (eV/atom). PROVENANCE CAVEAT: the absolute energy zero is "
        "model + functional specific (the head fixes the training data and its "
        "reference energies), so cross-model or cross-functional agreement must "
        "be on RELATIVE energies, not absolute."
    ),
)


MACE_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="mace",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() with a MACE ASE calculator (eV/A, shape (n_atoms, 3), base.py:636)",
    },
    notes=(
        "Per-atom Cartesian forces, eV/A (atoms.get_forces(), base.py:636). "
        "MACE forces are CONSERVATIVE: F = -dE/dr computed by autograd off the "
        "energy graph (mace.py:610 'differentiate energy w.r.t. displacement'), "
        "so energy is conserved in NVE. force_type='conservative' (contrast the "
        "fairchem esen-*-direct checkpoints, whose forces are a separate head). "
        "QE grounds Forces in Ry/bohr."
    ),
)


MACE_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="mace",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() with a MACE ASE calculator (eV/A^3, ASE Voigt 6-vector, base.py:642)",
    },
    notes=(
        "Cell-averaged stress, eV/A^3, ASE Voigt 6-vector in order "
        "(xx, yy, zz, yz, xz, xy) (atoms.get_stress(), base.py:642; MACE emits "
        "full_3x3_to_voigt_6_stress, mace.py:726). UNIT: eV/A^3, standardized "
        "project-wide (base.py:643-644), NOT GPa. SIGN: ASE stress is "
        "TENSILE-POSITIVE (sigma = (1/V) dU/deps), the OPPOSITE sign of the map "
        "store's compression-positive sigma_store; the factor to the store "
        "convention is -1 (per the atomate2-vasp scan's verified sign chain, the "
        "same -1 the ml-mlip-benchmark applies to VASP kbar targets, "
        "run_benchmark.py:139). ORDER: ASE Voigt (xx,yy,zz,yz,xz,xy) DIFFERS "
        "from LAMMPS (xx,yy,zz,xy,xz,yz); a cross-engine EXPECTED_AGREE against "
        "the lammps Potential/Stress must renormalize the Voigt order."
    ),
)


# ---------------------------------------------------------------------------
# Operator-level spec (diagnostic: how a MACE checkpoint realizes the energy)
# ---------------------------------------------------------------------------

MACE_EVALUATE_POTENTIAL_ENERGY = OperatorRepresentationSpec(
    operator=evaluate_potential_energy,
    representation_name="mace",
    discretization_choices={
        "model_name": (
            "the MACE checkpoint id after alias resolution (wrapper default "
            "MACE -> MACE-MH-1); selects the PES the model was trained to "
            "reproduce (mace_wrapper.py:17-50)"
        ),
        "head": (
            "for multi-head (MH) models the training-data head, default "
            "'omat_pbe' (mace_wrapper.py:203-212); it fixes the functional and "
            "reference energies, so it is provenance, not cosmetic"
        ),
        "is_fine_tuned": (
            "foundation checkpoint vs a fine-tuned one (base.py:321); changes "
            "the PES, recorded in instance conditions"
        ),
    },
    notes=(
        "A MACE checkpoint realizes evaluate_potential_energy (method "
        "mlip_inference), not the Kohn-Sham solve_ground_state: a single "
        "forward/backward pass of a trained message-passing "
        "network gives the energy head plus its autograd forces and stress. Unlike "
        "the QE realization there is no k-mesh / smearing / conv_thr; the "
        "discretization of THIS operator is the model choice itself "
        "(model_name, head, is_fine_tuned), which fixes the PES being "
        "represented. Two instances with different checkpoints or heads realize "
        "DIFFERENT Potentials and must record them in the conditions. "
        "MATCALC-DRIVER DOUBLE-PROVENANCE (matcalc/ASE scan): matcalc's "
        "property calculators (ElasticityCalc, EOSCalc, PhononCalc, "
        "AdsorptionCalc, ...) drive THIS same MACE checkpoint through the ASE "
        "calculator; each derived node they produce (elastic moduli, the "
        "EOS-route bulk modulus, phonons, the adsorption energy) carries a "
        "TWO-LAYER provenance: the matcalc DRIVER + its scheme (strain grid, "
        "volume scan n_points, supercell / mesh / displacement, optimizer / "
        "fmax / cell_filter, all matcalc-owned discretizations) AND this MACE "
        "checkpoint (the true PES). matcalc mints no unit basis of its own "
        "(only eVA3ToGPa, a scipy conversion), so it earns no representation; its "
        "discretization schemes ride the driven-node operator specs, this "
        "checkpoint is the physics, and both must be recorded for the derived "
        "value to be reproducible."
    ),
)


# ---------------------------------------------------------------------------
# Relaxations (added 2026-12-05, MACE relaxations on MaterialsCodeGraph, T170)
# ---------------------------------------------------------------------------
#
# A MACE checkpoint drives a variable-cell relaxation through ASE: the
# calculator loaded by path (mace-torch v0.3.17, mace/calculators/mace.py:80-116,
# MACECalculator(model_paths=..., default_dtype=...)), an ASE optimizer, the
# FrechetCellFilter for the cell (ase 3.26.0, ase/filters.py:501) and, when
# the run keeps the symmetry, ase.constraints.FixSymmetry (ase/constraints.py:
# 2302-2316, spglib). The relaxed cell is recorded on CubicLatticeParameter for
# a cubic result and on VolumePerAtom for any result.

_MACE_RELAX_CHOICES = {
    "potential_sha256": (
        "sha256 of the checkpoint file, the model's uid in the registry "
        "(MACE-MPA-0 medium: 75428afe3a1d7d8062e19bcaabd5c433623cabf308242ec9fb493e38604fb638, "
        "docs/data/models/mace-mpa-0-medium.json). The Potential is the file, "
        "so a checkpoint is cited by its bytes, never by a name a download "
        "helper resolves"
    ),
    "precision": (
        "the float dtype the model runs in, MACECalculator default_dtype. "
        "Pass it explicitly: the empty default keeps the dtype the model was "
        "saved in (mace.py:361-374), so an unstated run depends on the file"
    ),
    "optimizer": "the ase.optimize optimizer (FIRE or LBFGS) and its parameters",
    "fmax_eV_per_A": (
        "the force threshold, eV/A. Under the FrechetCellFilter the "
        "optimizer's forces include the cell's generalized forces, "
        "V (sigma + P) / exp_cell_factor (ase/filters.py:615-669), so with "
        "the default exp_cell_factor = N the threshold bounds the atomic "
        "forces and the residual stress times the volume per atom: 0.01 "
        "eV/A at 16.5 A^3 per atom allows about 0.1 GPa"
    ),
    "exp_cell_factor": (
        "FrechetCellFilter's cell scaling (ase/filters.py:599-601, default "
        "the atom count N). The cell's generalized force is divided by it, "
        "so it sets the residual stress that fmax_eV_per_A allows"
    ),
    "max_steps": "the optimizer's step limit; a run that reaches it has not converged",
    "pressure_GPa": (
        "the target pressure, GPa, passed as FrechetCellFilter "
        "scalar_pressure in ASE units (eV/A^3, ase.units.GPa)"
    ),
    "cell_filter": (
        "FrechetCellFilter (ase/filters.py:501): the cell moves with the "
        "atoms. Without a cell filter the cell is fixed, and the run records "
        "neither CubicLatticeParameter nor VolumePerAtom"
    ),
    "keep_symmetry": (
        "whether ase.constraints.FixSymmetry holds the starting space group. "
        "It symmetrizes the staged structure at symprec when it is attached "
        "(refine_symmetry, constraints.py:2309-2316), then symmetrizes forces "
        "and stress at every step, so the result is a stationary point within "
        "that symmetry and need not be a minimum"
    ),
    "symprec": (
        "the spglib tolerance FixSymmetry uses, A (ASE default 0.01). It sets "
        "which symmetry is imposed, so it is a run setting"
    ),
}

_MACE_RELAX_NOTES = (
    "The relaxation runs on the ASE calculator of one checkpoint file, loaded "
    "by path with MACECalculator(model_paths=...), never with the mace_mp() "
    "helper, which resolves a model name to a download. The checkpoint is a "
    "pickled PyTorch module that mace-torch loads with torch.load "
    "(mace.py:274), so only an allowlisted file is ever loaded. A value is "
    "recorded only when the optimizer converged within max_steps at "
    "fmax_eV_per_A, the cell was free to move, and the energy, forces and "
    "stress are finite. The energy at the relaxed structure is recorded on "
    "evaluate_potential_energy, never on solve_ground_state, and its zero is "
    "the model's: MACE-MP models are fitted to raw VASP energies of MPtrj "
    "(MACE-MPA-0: MPtrj and sAlex, PBE and PBE+U), which are not comparable "
    "with Materials Project's corrected energies (mace README at v0.3.17). "
    "The relaxed structure's sha256 goes in provenance, with the step count, "
    "the final maximum force, the final stress, the space group found before "
    "and after, and the tolerances of the acceptance checks. The staged "
    "structure's sha256 is a condition."
)

MACE_CUBIC_LATTICE_PARAMETER = SpaceRepresentationSpec(
    space=CUBIC_LATTICE_PARAMETER,
    representation_name="mace",
    observable_units={"a_lat": "angstrom"},
    code_api={
        "a_lat": "relaxed ase.Atoms after the optimizer converges: atoms.cell.volume, len(atoms), and spglib's standardized conventional cell of the relaxed atoms",
    },
    notes=(
        "a_lat in A from the relaxed cell, never from the staged one. With "
        "V_cell the volume of the relaxed cell, N_cell its atom count and "
        "N_conv the atom count of spglib's standardized conventional cell of "
        "the relaxed structure, a_lat = (V_cell N_conv / N_cell)^(1/3). That "
        "holds for a primitive cell, a conventional cell and any supercell, "
        "and for the P, I and F lattices. A rule that takes the lattice "
        "points per cell from the metric of the relaxed cell alone is wrong "
        "for a supercell: a 2x2x2 supercell of an fcc primitive cell has the "
        "fcc metric and would give 2 a_lat. Recorded only when spglib finds a "
        "cubic space group (195 to 230) for the relaxed structure at a "
        "tolerance stated in provenance."
    ),
)

MACE_VOLUME_PER_ATOM = SpaceRepresentationSpec(
    space=VOLUME_PER_ATOM,
    representation_name="mace",
    observable_units={"v_at": "angstrom_cubed"},
    code_api={
        "v_at": "relaxed ase.Atoms after the optimizer converges: atoms.cell.volume / len(atoms) (A^3 per atom)",
    },
    notes=(
        "v_at = V_cell / N_cell of the relaxed cell, A^3 per atom. Any cell "
        "and any symmetry. A relaxation at fixed cell returns the staged "
        "volume and records none."
    ),
)

MACE_RELAX_CUBIC_LATTICE_PARAMETER = OperatorRepresentationSpec(
    operator=relax_cubic_lattice_parameter,
    representation_name="mace",
    discretization_choices=dict(_MACE_RELAX_CHOICES),
    notes=(
        "MACE realizes relax_cubic_lattice_parameter as an ASE variable-cell "
        "relaxation under the checkpoint's PES. " + _MACE_RELAX_NOTES
    ),
)

MACE_RELAX_VOLUME_PER_ATOM = OperatorRepresentationSpec(
    operator=relax_volume_per_atom,
    representation_name="mace",
    discretization_choices=dict(_MACE_RELAX_CHOICES),
    notes=(
        "MACE realizes relax_volume_per_atom as an ASE variable-cell "
        "relaxation under the checkpoint's PES, for a cell of any symmetry. "
        + _MACE_RELAX_NOTES
    ),
)
