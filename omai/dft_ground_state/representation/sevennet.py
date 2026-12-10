r"""SevenNet (Scalable Equivariant-Enabled Neural Network) adapter specs.

Anchored in ``scans/sevennet.json`` (primary source: ``MDIL-SNU/SevenNet``
tag ``v0.13.0``, commit ``3a7552c28b95cacd63040122128671cdf8f1cda8``, MIT per
``LICENSE`` lines 1-21 and ``pyproject.toml:13``). Reuses four existing map
nodes across Sources and Ground state plus one ground-state operator spec with
zero new nodes and zero map identity churn:

  operator Space   SevenNet API                                                    native -> served
  ---------------  --------------------------------------------------------------  --------------------
  Potential        sevenn.calculator.SevenNetCalculator(model=..., modal=...)      opaque (PyTorch ckpt)
  TotalEnergy      atoms.get_potential_energy() (sevenn/calculator.py:194,206)     eV per cell -> eV
  Forces           atoms.get_forces() (sevenn/nn/force_output.py:50,100)           eV/A -> eV/A
  Stress           atoms.get_stress() (sevenn/calculator.py:198-203)               tensile eV/A^3 -> eV/A^3

Convention traps pinned by this module:
  * Double-negation and Voigt permutation on Stress: inside the model,
    ForceStressOutput (sevenn/nn/force_output.py:112-122) and
    EdgeForceStressOutput (force_output.py:236-237) store KEY.PRED_STRESS as
    compression-positive -(1/V) dE/d(strain) in eV/A^3 with component order
    (xx, yy, zz, xy, yz, zx). SevenNetCalculator.output_to_results()
    (sevenn/calculator.py:198-203) negates (-output[KEY.PRED_STRESS]) and
    permutes indices [[0, 1, 2, 4, 5, 3]] into ASE Voigt order
    (xx, yy, zz, yz, xz, xy). Thus atoms.get_stress() is tensile-positive
    (negate by -1 for the map's compression-positive Stress), while raw
    output[KEY.PRED_STRESS] is already compression-positive in LAMMPS-like order.
  * Multi-fidelity modal discriminant: for multi-fidelity models such as
    SevenNet-MF-ompa, modal (sevenn/calculator.py:170) selects the DFT
    reference functional and energy zero, so both model and modal must be
    recorded in provenance.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.edges import solve_ground_state
from omai.dft_ground_state.operator.nodes import (
    FORCES,
    STRESS,
    TOTAL_ENERGY,
)
from omai.materials.operator.shared_primitives import POTENTIAL
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)


SEVENNET_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="sevennet",
    code_api={
        "potential": "sevenn.calculator.SevenNetCalculator(model=..., modal=..., device=...) (sevenn/calculator.py:20-181)",
    },
    notes=(
        "A trained SevenNet E(3)-equivariant graph neural network potential "
        "loaded through sevenn.calculator.SevenNetCalculator (for example "
        "SevenNet-0, SevenNet-omat, or multi-fidelity SevenNet-MF-ompa, or a "
        "locally trained checkpoint). Record the checkpoint id or SHA-256, "
        "multi-fidelity modal (if applicable, sevenn/calculator.py:170), "
        "acceleration backend (standard, CuEquivariance, FlashTP, or OEQ), and "
        "device precision in provenance."
    ),
)


SEVENNET_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="sevennet",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via SevenNetCalculator (sevenn/calculator.py:194,205-206; eV per cell)",
    },
    notes=(
        "Predicted total potential energy in eV per simulation cell "
        "(free_energy equals energy in sevenn/calculator.py:205-206; atomic "
        "energies are in results['energies']). The energy zero depends on "
        "the checkpoint and multi-fidelity modal, so never subtract absolute "
        "energies across different checkpoints or modals."
    ),
)


SEVENNET_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="sevennet",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via SevenNetCalculator (conservative autograd -dE/dr in sevenn/nn/force_output.py:50,100; eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F = -dE/dr in eV/A computed by PyTorch "
        "autograd in sevenn/nn/force_output.py:50,100 (or pairwise edge "
        "gradients in EdgeForceStressOutput, lines 185-195), so forces are "
        "conservative."
    ),
)


SEVENNET_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="sevennet",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via SevenNetCalculator (sevenn/calculator.py:198-203 negates KEY.PRED_STRESS and permutes [[0,1,2,4,5,3]] to tensile-positive ASE Voigt eV/A^3; negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy). SIGN AND ORDER CHAIN: sevenn/nn/force_output.py:112-122 and "
        "236-237 emit KEY.PRED_STRESS as compression-positive -(1/V) dE/d(eps) "
        "in order (xx, yy, zz, xy, yz, zx). SevenNetCalculator.output_to_results() "
        "(sevenn/calculator.py:198-203) applies -output[KEY.PRED_STRESS] and "
        "reorders [[0, 1, 2, 4, 5, 3]] to tensile-positive ASE Voigt. Negate "
        "atoms.get_stress() by -1 to match the map's compression-positive Stress."
    ),
)


SEVENNET_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="sevennet",
    discretization_choices={
        "model_and_modal": (
            "Checkpoint id or SHA-256 plus multi-fidelity modal selection "
            "(sevenn/calculator.py:170) fixing the DFT reference functional."
        ),
        "kernel_backend": (
            "Optional equivariant kernel flags enable_cueq, enable_flash, or "
            "enable_oeq (sevenn/calculator.py:307-309)."
        ),
        "precision": "float32 vs float64 inference precision and CPU/CUDA device.",
    },
    notes=(
        "Single forward/backward pass of SevenNet computing TotalEnergy, "
        "conservative Forces, and Stress via SevenNetCalculator."
    ),
)
