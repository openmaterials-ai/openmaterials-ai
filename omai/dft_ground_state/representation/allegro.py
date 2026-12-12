r"""Allegro (strictly local E(3)-equivariant MLIP in NequIP) adapter specs.

Anchored in ``scans/allegro.json`` (primary sources: ``mir-group/allegro``
tag ``v0.8.3``, commit ``8bd074c87645b3f0c3c0cd45c73db3fea4eb270f``, MIT, and
``mir-group/nequip`` tag ``v0.19.2``, commit ``627ea6cea84836117e20f15731ac841e176667c0``,
MIT). Reuses six existing map nodes across Sources and Ground state with zero
new nodes and zero map identity churn:

  operator Space            Allegro / NequIP API                                                     native -> served
  ------------------------  -----------------------------------------------------------------------  ----------------
  Potential                 nequip.integrations.ase.NequIPCalculator.from_compiled_model()           compiled .nequip.pt2
  TotalEnergy               atoms.get_potential_energy() (ASE calculator)                            dataset units -> eV
  Forces                    atoms.get_forces() (conservative autograd -dE/dr)                        dataset units -> eV/A
  Stress                    atoms.get_stress() (ASE Voigt 6-vector, tensile +)                       dataset units -> eV/A^3
  PotentialEnergyFitError   EnergyForceMetrics / EnergyForceStressMetrics: per_atom_energy_rmse      dataset units -> eV/atom
  PotentialForceFitError    EnergyForceMetrics / EnergyForceStressMetrics: forces_rmse               dataset units -> eV/A

Convention traps pinned by this module:
  * Allegro is strictly local (no multi-hop message passing): cutoff r_max bounds
    interaction range directly, fitting LAMMPS spatial decomposition across GPUs
    (Musaelian et al. 2023).
  * Forces are conservative (-dE/dr by automatic differentiation off the pair-energy
    sum via ForceStressOutput in nequip/nn/grad_output.py).
  * NequIP calculator outputs and metrics inherit the physical units of the training
    dataset (docs/guide/configuration/metrics.md). NequIPCalculator converts only
    through energy_units_to_eV and length_units_to_A (both default 1.0 in
    nequip/integrations/ase.py), so training labels must be in eV and Angstrom or
    those scale factors must be recorded and applied.
  * ASE stress is tensile-positive in ASE Voigt order (xx, yy, zz, yz, xz, xy)
    via full_3x3_to_voigt_6_stress in nequip/integrations/ase.py, opposite sign
    to the store's compression-positive convention (-1 factor).
  * Allegro-OAM-* foundation potentials are served from nequip.net. A run records
    the nequip.net model id and version, or the checkpoint sha256 of a locally
    trained model.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.edges import solve_ground_state
from omai.dft_ground_state.operator.nodes import (
    FORCES,
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    STRESS,
    TOTAL_ENERGY,
)
from omai.materials.operator.shared_primitives import POTENTIAL
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)

_UNIT_CONDITION = (
    "NequIP outputs and metrics inherit the physical units of the training dataset "
    "(docs/guide/configuration/metrics.md). NequIPCalculator converts only through "
    "energy_units_to_eV and length_units_to_A (both default 1.0 in "
    "nequip/integrations/ase.py), so training labels must be in eV and Angstrom "
    "or those conversion factors must be recorded and applied."
)

_ROUTES = (
    "Test-split route: run: [train, test] (or a new run: [test] whose model is loaded with ModelFromCheckpoint or from a package file) "
    "with a test split disjoint from the train and validation splits, reporting "
    "test0_epoch/per_atom_energy_rmse and test0_epoch/forces_rmse "
    "(nequip/train/lightning.py and nequip/train/metrics_manager.py). "
    "Record the model form and checkpoint sha256 (plus base model if fine-tuned), "
    "training-set sha256, held-out test-set sha256, and reference settings hash. "
    "val*_epoch metrics (which drive checkpoint selection and early stopping) and "
    "train_metric_epoch values are not this node. " + _UNIT_CONDITION
)


ALLEGRO_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="allegro",
    code_api={
        "potential": (
            "nequip.integrations.ase.NequIPCalculator.from_compiled_model(compile_path, device='cuda') "
            "with nequip-compile <ckpt> <out>.nequip.pt2 --mode aotinductor --target ase --device cuda"
        ),
    },
    notes=(
        "A trained and compiled Allegro strictly local E(3)-equivariant interatomic "
        "potential running inside the NequIP framework (PyPI package nequip-allegro "
        "with mutually exclusive CuEquivariance or custom Triton GPU acceleration). "
        "Compiled via nequip-compile (--mode aotinductor --target ase for .nequip.pt2, "
        "or --mode torchscript on PyTorch < 2.10 for .nequip.pth) and loaded through "
        "nequip.integrations.ase.NequIPCalculator.from_compiled_model. "
        "Allegro-OAM-* foundation potentials are served from nequip.net "
        "(docs/guide/getting-started/foundation_potentials.md, citing arXiv:2607.28461 "
        "when used). A run records the nequip.net model id and version, or the "
        "checkpoint sha256 of a locally trained model, together with r_max, l_max, "
        "num_layers, training dataset and functional, and float32 vs float64 precision."
    ),
)


ALLEGRO_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="allegro",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via nequip.integrations.ase.NequIPCalculator (eV per cell)",
    },
    notes=(
        "Allegro-predicted total potential energy of the periodic cell or molecule "
        "in eV per cell, summed over strictly local pair energies. Absolute zero is "
        "specific to the DFT training dataset and per-species atomic shifts. Never "
        "subtract across distinct checkpoints or DFT functionals. " + _UNIT_CONDITION
    ),
)


ALLEGRO_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="allegro",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via nequip.integrations.ase.NequIPCalculator (conservative autograd -dE/dr, eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F = -dE/dr in eV/A computed by PyTorch automatic "
        "differentiation through ForceStressOutput (nequip/nn/grad_output.py), so "
        "the force field is conservative (Musaelian 2023). " + _UNIT_CONDITION
    ),
)


ALLEGRO_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="allegro",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via nequip.integrations.ase.NequIPCalculator (ASE Voigt 6-vector, eV/A^3)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 via ASE Voigt 6-vector (xx, yy, zz, yz, xz, xy), "
        "computed by ForceStressOutput and converted with full_3x3_to_voigt_6_stress "
        "in nequip/integrations/ase.py. ASE and NequIP sign convention is tensile-positive "
        "(sigma_ij = (1/Omega) dE/d(eta_ji) per docs/guide/reference/conventions.md), "
        "opposite to the store's compression-positive convention (-1 factor). " + _UNIT_CONDITION
    ),
)


ALLEGRO_POTENTIAL_ENERGY_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_ENERGY_FIT_ERROR,
    representation_name="allegro",
    observable_units={"rmse_E": "ev_per_atom"},
    code_api={
        "rmse_E": "nequip-train (run: [train, test] or [test]) EnergyForceMetrics / EnergyForceStressMetrics: test0_epoch/per_atom_energy_rmse (eV/atom)",
    },
    notes=_ROUTES,
)


ALLEGRO_POTENTIAL_FORCE_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_FORCE_FIT_ERROR,
    representation_name="allegro",
    observable_units={"rmse_F": "eV_per_A"},
    code_api={
        "rmse_F": "nequip-train (run: [train, test] or [test]) EnergyForceMetrics / EnergyForceStressMetrics: test0_epoch/forces_rmse (eV/A)",
    },
    notes=_ROUTES,
)


ALLEGRO_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="allegro",
    discretization_choices={
        "checkpoint_id_or_sha256": (
            "nequip.net model id and version (for Allegro-OAM-* foundation potentials) "
            "or SHA-256 of a locally trained Allegro checkpoint, fixing the PES, "
            "training functional, and per-species energy shifts."
        ),
        "r_max_and_l_max": (
            "strictly local radial cutoff r_max (Angstrom), maximum rotation order "
            "l_max, and tensor-product layer depth num_layers."
        ),
        "precision": (
            "float32 vs float64 model precision."
        ),
        "compile_mode": (
            "nequip-compile mode: aotinductor (.nequip.pt2, with --target ase for ASE) "
            "or torchscript (.nequip.pth, supported only on PyTorch < 2.10 per "
            "nequip/scripts/compile.py)."
        ),
        "kernel_modifier": (
            "acceleration modifier: none, CuEquivariance, or custom Triton kernels "
            "(CuEquivariance and Triton are mutually exclusive)."
        ),
    },
    notes=(
        "One forward pass of the Allegro network gives TotalEnergy (on CPU or CUDA GPU). "
        "Its gradients with respect to positions and strain give Forces and Stress."
    ),
)
