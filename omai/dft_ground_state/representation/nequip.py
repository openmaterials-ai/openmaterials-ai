r"""NequIP (E(3)-equivariant message-passing MLIP framework) adapter specs.

Anchored in ``scans/nequip.json`` (primary source: ``mir-group/nequip`` tag
``v0.19.2``, commit ``627ea6cea84836117e20f15731ac841e176667c0``, MIT per
``LICENSE`` lines 1-22 and ``CITATION.cff:4``). Reuses six existing map nodes
across Sources and Ground state plus one ground-state operator spec with zero
new nodes and zero map identity churn:

  operator Space            NequIP API                                                     native -> served
  ------------------------  -------------------------------------------------------------  ----------------
  Potential                 nequip.integrations.ase.NequIPCalculator.from_compiled_model() compiled model
  TotalEnergy               atoms.get_potential_energy() (nequip/integrations/ase.py:112)  dataset -> eV
  Forces                    atoms.get_forces() (nequip/nn/grad_output.py:224-229)          dataset -> eV/A
  Stress                    atoms.get_stress() (nequip/nn/grad_output.py:249-268, ase:140) tensile -> eV/A^3
  PotentialEnergyFitError   EnergyForceMetrics / EnergyForceStressMetrics per_atom E RMSE  dataset -> eV/atom
  PotentialForceFitError    EnergyForceMetrics / EnergyForceStressMetrics forces RMSE      dataset -> eV/A

Conventions pinned by this module:
  * Units come from the data set. NequIPCalculator (nequip/integrations/ase.py:44-64)
    converts outputs only by energy_units_to_eV and length_units_to_A, both
    1.0 by default. Training labels in eV and Angstrom need no factor.
    Otherwise the factors are recorded and applied.
  * Stress sign and Voigt order. ForceStressOutput (nequip/nn/grad_output.py:232-268)
    divides dE/d(displacement) by the cell volume, which gives tensile-positive
    stress. It then stores virial = -stress * V (line 275). NequIPCalculator
    (ase.py:134-141) converts the 3x3 stress with full_3x3_to_voigt_6_stress
    to ASE Voigt order (xx, yy, zz, yz, xz, xy). The map's Stress is
    compression-positive, so the served value is atoms.get_stress() times -1.
  * NequIP and Allegro. NequIP uses multi-hop E(3)-equivariant message
    passing (NequIPGNNModel, Batzner 2022). Allegro is strictly local and is
    built on the same framework (Tan 2026).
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
    "NequIP outputs and metrics inherit the physical units of the training "
    "dataset. NequIPCalculator converts only through energy_units_to_eV and "
    "length_units_to_A (both default 1.0 in nequip/integrations/ase.py:44-64), "
    "so training labels must be in eV and Angstrom or those scale factors must "
    "be recorded and applied."
)

_ROUTES = (
    "Test-split route: run: [train, test] (or a new run: [test] loading the "
    "model via ModelFromCheckpoint or a package file) with a test split "
    "disjoint from train and validation splits, reporting "
    "test0_epoch/per_atom_energy_rmse and test0_epoch/forces_rmse. Record "
    "checkpoint SHA-256, training-set SHA-256, held-out test-set SHA-256, and "
    "reference DFT settings hash. val*_epoch and train_metric_epoch values "
    "are not this node. " + _UNIT_CONDITION
)


NEQUIP_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="nequip",
    code_api={
        "potential": "nequip.integrations.ase.NequIPCalculator.from_compiled_model(compile_path, device=...) (nequip/integrations/ase.py:13-101)",
    },
    notes=(
        "A trained and compiled NequIP E(3)-equivariant message-passing "
        "interatomic potential (NequIPGNNModel) compiled via nequip-compile "
        "(--mode aotinductor for .nequip.pt2 or --mode torchscript for "
        ".nequip.pth) and loaded via NequIPCalculator.from_compiled_model. "
        "Record checkpoint SHA-256 (or nequip.net model id and version if "
        "using a foundation model), r_max, l_max, num_layers, parity, training "
        "dataset and functional, and float32 vs float64 precision."
    ),
)


NEQUIP_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="nequip",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via NequIPCalculator (nequip/integrations/ase.py:111-120, eV per cell)",
    },
    notes=(
        "Predicted total potential energy in eV per cell. free_energy equals "
        "energy (nequip/integrations/ase.py:119-120). The model is fitted to "
        "the DFT energies of its training data, with per-species shifts, so "
        "E_tot carries the reference of that data: code, functional and "
        "pseudopotentials. Never subtract energies from different checkpoints "
        "or functionals. "
        + _UNIT_CONDITION
    ),
)


NEQUIP_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="nequip",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via NequIPCalculator (conservative autograd -dE/dr in nequip/nn/grad_output.py:224-229, ase.py:129-133, eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F = -dE/dr in eV/A computed by PyTorch "
        "autograd in nequip/nn/grad_output.py:224-229, so forces are "
        "conservative. " + _UNIT_CONDITION
    ),
)


NEQUIP_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="nequip",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via NequIPCalculator (nequip/nn/grad_output.py:249-275 and ase.py:134-141, tensile-positive ASE Voigt 6-vector in eV/A^3, negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy). nequip/nn/grad_output.py:249-275 computes "
        "tensile-positive stress = +(1/V) dE/d(displacement) and defines "
        "virial = -stress * V (line 275). NequIPCalculator (ase.py:134-141) "
        "converts the 3x3 stress via full_3x3_to_voigt_6_stress. The map's "
        "Stress is compression-positive, so the served value is the NequIP "
        "value times -1. " + _UNIT_CONDITION
    ),
)


NEQUIP_POTENTIAL_ENERGY_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_ENERGY_FIT_ERROR,
    representation_name="nequip",
    observable_units={"rmse_E": "ev_per_atom"},
    code_api={
        "rmse_E": "nequip-train (run: [train, test] or ModelFromCheckpoint [test]) EnergyForceMetrics / EnergyForceStressMetrics: test0_epoch/per_atom_energy_rmse (eV/atom)",
    },
    notes=_ROUTES,
)


NEQUIP_POTENTIAL_FORCE_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_FORCE_FIT_ERROR,
    representation_name="nequip",
    observable_units={"rmse_F": "eV_per_A"},
    code_api={
        "rmse_F": "nequip-train (run: [train, test] or ModelFromCheckpoint [test]) EnergyForceMetrics / EnergyForceStressMetrics: test0_epoch/forces_rmse (eV/A)",
    },
    notes=_ROUTES,
)


NEQUIP_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="nequip",
    discretization_choices={
        "checkpoint_sha256": (
            "SHA-256 of the trained NequIP checkpoint (or nequip.net model id "
            "and version) fixing the PES and training reference functional."
        ),
        "r_max_l_max_and_layers": (
            "Radial cutoff r_max (Angstrom), rotation order l_max, parity, "
            "and message-passing layer count num_layers."
        ),
        "unit_scale_and_precision": (
            "NequIPCalculator energy_units_to_eV, length_units_to_A, and "
            "float32 vs float64 model precision."
        ),
    },
    notes=(
        "One forward and backward pass of a compiled NequIP model through "
        "NequIPCalculator gives TotalEnergy, conservative Forces and Stress."
    ),
)
