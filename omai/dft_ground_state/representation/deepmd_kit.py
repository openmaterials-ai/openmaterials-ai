r"""DeePMD-kit (Deep Potential multi-backend MLIP package) adapter specs.

Anchored in ``scans/deepmd-kit.json`` (primary source: ``deepmodeling/deepmd-kit``
tag ``v3.2.1``, commit ``0df487b8fe5be2328edb57756d0575df280e554b``,
LGPL-3.0-or-later per ``LICENSE``, ``pyproject.toml:19``, ``README.md:286-287``,
and ``deepmd/calculator.py:1``). Reuses four existing map nodes across Sources
and Ground state plus one ground-state operator spec with zero new nodes and
zero map identity churn:

  operator Space   DeePMD-kit API                                               native -> served
  ---------------  -----------------------------------------------------------  --------------------
  Potential        deepmd.calculator.DP(model=..., head=...) (calculator:138)   opaque (.pt/.pth/.pb)
  TotalEnergy      atoms.get_potential_energy() (deepmd/calculator.py:348-350)  eV per cell -> eV
  Forces           atoms.get_forces() (deepmd/calculator.py:351)                eV/A -> eV/A
  Stress           atoms.get_stress() (deepmd/calculator.py:356-364)            tensile eV/A^3 -> eV/A^3

Conventions pinned by this module:
  * Virial and stress sign. DeepPot.eval() returns a 3x3 virial in eV, stored
    in results['virial'] (deepmd/calculator.py:340-353). DP.calculate()
    computes stress = -0.5 * (virial + virial.T) / atoms.get_volume() in
    eV/A^3 (calculator.py:356-364). The source comment calls this the usual
    convention, with tensile stress positive. The tensor is packed in ASE
    Voigt order stress.flat[[0, 4, 8, 5, 2, 1]] (xx, yy, zz, yz, xz, xy).
    The map's Stress is compression-positive, so the served value is
    atoms.get_stress() times -1.
  * Conservative forces need an energy fitting. With fitting_net type 'ener',
    EnergyModel takes the force as the coordinate derivative of the energy
    and the virial as the cell derivative (deepmd/pt/model/model/ener_model.py:92-97).
    With 'direct_force' or 'direct_force_ener' (deepmd/pt/model/task/ener.py:100-103)
    the energy is not differentiable in r, and the force is the directly
    predicted dforce (ener_model.py:98-99). Those forces are not -dE/dr, and
    no virial is formed from the energy. The fitting type belongs in
    provenance.
  * Backends and heads. Zeng 2025 describes the v3 framework with
    TensorFlow, PyTorch, JAX and PaddlePaddle backends. Release v3.0.0
    shipped TensorFlow, PyTorch, JAX and the NumPy DP backend, and Paddle
    arrived in v3.1.0a0 (2025-03-30). A multi-task model selects one
    training data set through head, which fixes the reference DFT settings.
  * Frame conditioning. DP.calculate() passes atoms.info['fparam'],
    atoms.info['aparam'] and atoms.info['charge_spin'] to DeepPot.eval()
    (deepmd/calculator.py:337-339). charge_spin was decoupled from fparam in
    v3.2.0b0 (2026-06-06). Charge and spin multiplicity belong in provenance
    for conditioned models.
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


DEEPMD_KIT_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="deepmd-kit",
    code_api={
        "potential": "deepmd.calculator.DP(model=..., head=...) wrapping deepmd.infer.DeepPot (deepmd/calculator.py:138-214)",
    },
    notes=(
        "A trained DeePMD-kit Deep Potential model (.pt/.pth PyTorch, .pb "
        "TensorFlow, JAX, or Paddle artifact) loaded via deepmd.calculator.DP. "
        "Provenance records the model filename and SHA-256, the backend, the "
        "fitting_net type ('ener' or 'direct_force_ener'), the multi-task head "
        "if any, and any charge_spin, fparam or aparam conditioning "
        "(deepmd/calculator.py:337-339)."
    ),
)


DEEPMD_KIT_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="deepmd-kit",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via deepmd.calculator.DP (deepmd/calculator.py:348-350, eV per cell)",
    },
    notes=(
        "Predicted total potential energy in eV per cell. DP sets free_energy "
        "equal to energy (deepmd/calculator.py:348-350). The model is fitted "
        "to the DFT energies of its training data, so E_tot carries the "
        "reference of that data: the DFT code, functional, pseudopotentials "
        "and any energy shift applied to the labels. It compares directly "
        "only with energies computed the same way. A multi-task head selects "
        "one such data set. Never subtract energies from different "
        "checkpoints or heads."
    ),
)


DEEPMD_KIT_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="deepmd-kit",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via deepmd.calculator.DP (deepmd/calculator.py:351, eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces in eV/A from DeepPot.eval(), stored as "
        "results['forces'] (deepmd/calculator.py:351). With an 'ener' fitting "
        "they are F = -dE/dr by automatic differentiation and are conservative "
        "(deepmd/pt/model/model/ener_model.py:92-93). With a 'direct_force' or "
        "'direct_force_ener' fitting they are the predicted dforce "
        "(ener_model.py:98-99) and are not gradients of E_tot."
    ),
)


DEEPMD_KIT_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="deepmd-kit",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via deepmd.calculator.DP (deepmd/calculator.py:356-364 computes tensile-positive -0.5*(virial+virial.T)/V in ASE Voigt [0,4,8,5,2,1], eV/A^3, negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy). DeepPot.eval() returns a 3x3 virial tensor in eV "
        "(deepmd/calculator.py:352-353). DP.calculate() (lines 356-364) "
        "computes stress = -0.5 * (virial + virial.T) / atoms.get_volume() "
        "(tensile-positive Cauchy stress) and packs stress.flat[[0, 4, 8, 5, "
        "2, 1]] for ASE. Negate atoms.get_stress() by -1 to match the map's "
        "compression-positive Stress. The virial is the cell derivative of "
        "the energy only for an 'ener' fitting "
        "(deepmd/pt/model/model/ener_model.py:94-95)."
    ),
)


DEEPMD_KIT_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="deepmd-kit",
    discretization_choices={
        "model_sha256_and_backend": (
            "Checkpoint SHA-256 and inference backend (PyTorch, TensorFlow, "
            "JAX, or Paddle)."
        ),
        "head_and_conditioning": (
            "Multi-task head selection plus optional atoms.info charge_spin, "
            "fparam, and aparam values (deepmd/calculator.py:337-339)."
        ),
        "fitting_type": (
            "fitting_net type: 'ener' gives conservative forces and the virial, "
            "'direct_force_ener' gives directly predicted forces "
            "(deepmd/pt/model/model/ener_model.py:92-99)."
        ),
        "precision": "float32 vs float64 inference precision and CPU/CUDA device.",
    },
    notes=(
        "Single evaluation of DeepPot.eval() via deepmd.calculator.DP "
        "computing TotalEnergy, Forces, virial, and symmetrized Stress."
    ),
)
