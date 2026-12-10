r"""SevenNet (Scalable Equivariant-Enabled Neural Network) adapter specs.

Anchored in ``scans/sevennet.json`` (primary source: ``MDIL-SNU/SevenNet``
tag ``v0.13.0``, commit ``3a7552c28b95cacd63040122128671cdf8f1cda8``, MIT per
``LICENSE`` lines 1-21 and ``pyproject.toml:13,17``). Reuses four existing map
nodes across Sources and Ground state plus one ground-state operator spec with
zero new nodes and zero map identity churn:

  operator Space   SevenNet API                                                    native -> served
  ---------------  --------------------------------------------------------------  --------------------
  Potential        sevenn.calculator.SevenNetCalculator(model=..., modal=...)      opaque (PyTorch ckpt)
  TotalEnergy      atoms.get_potential_energy() (sevenn/calculator.py:194,206)     eV per cell -> eV
  Forces           atoms.get_forces() (sevenn/nn/force_output.py:50,100)           eV/A -> eV/A
  Stress           atoms.get_stress() (sevenn/calculator.py:198-202)               tensile eV/A^3 -> eV/A^3

Conventions pinned by this module:
  * Stress sign and order. Inside the model, ForceStressOutput
    (sevenn/nn/force_output.py:105-125) and ForceStressOutputFromEdge
    (force_output.py:236-237) store KEY.PRED_STRESS as -(1/V) dE/d(strain)
    in eV/A^3. That is compression-positive, in the order (xx, yy, zz, xy,
    yz, zx). SevenNetCalculator.output_to_results() negates it and takes the
    components [0, 1, 2, 4, 5, 3] (sevenn/calculator.py:198-202). The result
    is tensile-positive in ASE Voigt order (xx, yy, zz, yz, xz, xy). The
    map's Stress is compression-positive, so the served value is
    atoms.get_stress() times -1.
  * Stress needs a periodic cell. A non-periodic structure has zero cell
    volume, and both output modules clamp it to 1e-3 A^3
    (force_output.py:103-108,228-234) instead of raising. The stress
    returned is then finite but has no physical meaning. Stress is served
    only for a periodic cell.
  * Multi-fidelity modal. A multi-fidelity model such as SevenNet-MF-ompa
    takes a modal argument (sevenn/calculator.py:160-170) that selects the
    DFT data set, and so the functional, the energy is fitted to. Provenance
    records both the model and the modal.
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
        "locally trained checkpoint). Record the checkpoint id and the SHA-256 "
        "of the checkpoint file actually loaded, the "
        "multi-fidelity modal (if applicable, sevenn/calculator.py:160-170), "
        "acceleration backend (standard, CuEquivariance, FlashTP, or OEQ), and "
        "device precision in provenance."
    ),
)


SEVENNET_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="sevennet",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via SevenNetCalculator (sevenn/calculator.py:194,205-206, eV per cell)",
    },
    notes=(
        "Predicted total potential energy in eV per simulation cell. "
        "free_energy equals energy (sevenn/calculator.py:205-206), and the "
        "atomic energies are in results['energies']. The model is fitted to "
        "the DFT energies of its training data, so E_tot carries the "
        "reference of that data: code, functional and pseudopotentials. A "
        "multi-fidelity modal selects one such data set. Never subtract "
        "energies from different checkpoints or modals."
    ),
)


SEVENNET_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="sevennet",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via SevenNetCalculator (conservative autograd -dE/dr in sevenn/nn/force_output.py:50,100, eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F = -dE/dr in eV/A computed by PyTorch "
        "autograd in sevenn/nn/force_output.py:50,100. ForceStressOutputFromEdge "
        "sums the gradients with respect to the edge vectors instead "
        "(force_output.py:182-195). The energy depends on positions only "
        "through the edge vectors, so both give conservative forces."
    ),
)


SEVENNET_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="sevennet",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via SevenNetCalculator (sevenn/calculator.py:198-202 negates KEY.PRED_STRESS and permutes [[0,1,2,4,5,3]] to tensile-positive ASE Voigt eV/A^3, negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy). sevenn/nn/force_output.py:105-125 and 236-237 emit "
        "KEY.PRED_STRESS as compression-positive -(1/V) dE/d(eps) "
        "in order (xx, yy, zz, xy, yz, zx). SevenNetCalculator.output_to_results() "
        "(sevenn/calculator.py:198-202) applies -output[KEY.PRED_STRESS] and "
        "reorders [[0, 1, 2, 4, 5, 3]] to tensile-positive ASE Voigt. Negate "
        "atoms.get_stress() by -1 to match the map's compression-positive Stress. "
        "Served only for a periodic cell. For a non-periodic structure the "
        "zero cell volume is clamped to 1e-3 A^3 (force_output.py:103-108,"
        "228-234), and the stress returned has no physical meaning."
    ),
)


SEVENNET_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="sevennet",
    discretization_choices={
        "model_and_modal": (
            "Checkpoint id and SHA-256 of the file loaded, plus multi-fidelity modal selection "
            "(sevenn/calculator.py:160-170) fixing the DFT reference functional."
        ),
        "kernel_backend": (
            "Optional equivariant kernel flags enable_cueq, enable_flash, or "
            "enable_oeq (sevenn/calculator.py:307-309)."
        ),
        "precision": "float32 vs float64 inference precision and CPU/CUDA device.",
    },
    notes=(
        "One forward and backward pass of SevenNet through SevenNetCalculator "
        "gives TotalEnergy, conservative Forces and Stress."
    ),
)
