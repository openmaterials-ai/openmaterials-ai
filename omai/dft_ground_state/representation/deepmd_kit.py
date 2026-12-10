r"""DeePMD-kit (Deep Potential multi-backend MLIP package) adapter specs.

Anchored in ``scans/deepmd-kit.json`` (primary source: ``deepmodeling/deepmd-kit``
tag ``v3.2.1``, commit ``0df487b8fe5be2328edb57756d0575df280e554b``,
LGPL-3.0-or-later per ``LICENSE``, ``pyproject.toml:19``, ``README.md:286-287``,
and ``deepmd/calculator.py:1``). Reuses four existing map nodes across Sources
and Ground state plus one ground-state operator spec with zero new nodes and
zero map identity churn:

  operator Space   DeePMD-kit API                                               native -> served
  ---------------  -----------------------------------------------------------  --------------------
  Potential        deepmd.calculator.DP(model=..., head=...) (calculator:138)   opaque model file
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
    The only other fitting that builds an EnergyModel is 'direct_force_ener'
    (deepmd/pt/model/model/__init__.py:442-443). A bare 'direct_force' fitting
    raises RuntimeError there (line 451). With 'direct_force_ener' the force
    is the directly predicted dforce (ener_model.py:98-99), which is not
    -dE/dr. The fitting type belongs in provenance.
  * Stress needs an 'ener' fitting and a periodic cell. A 'direct_force_ener'
    model forms no virial (ener_model.py:98-99). DeepPot still requests one,
    and the PyTorch DeepEval fills a missing output with NaN
    (deepmd/pt/infer/deep_eval.py:819-827), so the stress it yields is NaN.
    No Stress is served for a 'direct_force_ener' model. DP forms stress only
    when atoms.pbc has a periodic direction and raises
    PropertyNotImplementedError otherwise (calculator.py:316-319,365-366).
    Stress is served only for a periodic cell.
  * Backends and heads. Zeng 2025 describes the v3 framework with
    TensorFlow, PyTorch, JAX and PaddlePaddle backends. Not every model runs
    on every backend: the v3.0.0 release table lists DPA-2 without
    TensorFlow. Release v3.0.0 shipped TensorFlow, PyTorch, JAX and the NumPy
    DP backend, and Paddle arrived in v3.1.0a0 (2025-03-30). At v3.2.1
    deepmd/backend/ picks the backend from the file suffix: PyTorch (.pth,
    .pt), PyTorch-Exportable (.pte, .pt2), TensorFlow (.pb), TensorFlow2
    (.savedmodeltf), JAX (.hlo, .jax, .savedmodel), Paddle (.json, .pd) and
    DPModel (.dp, .yaml, .yml), plus named pretrained models. A multi-task
    model selects one training data set through head, which fixes the
    reference DFT settings.
  * The evaluated file. DP(..., freeze=True) on a .pt checkpoint exports
    <stem>-ase_single.pt2 and evaluates that file (calculator.py:244-275).
    freeze defaults to False (line 225). Provenance records the SHA-256 of
    the file actually evaluated, the exported .pt2 when frozen, together
    with the source checkpoint's SHA-256.
  * Frame conditioning. DP.calculate() passes atoms.info['fparam'],
    atoms.info['aparam'] and atoms.info['charge_spin'] to DeepPot.eval()
    (deepmd/calculator.py:337-339). Only a model trained with these inputs
    uses them. charge_spin was decoupled from fparam in v3.2.0b0
    (2026-06-06).
  * Species. DP maps elements to model types through the model's type_map,
    or through a caller-supplied type_dict when one is given
    (calculator.py:284-289). A wrong type_dict mislabels species without an
    error, so the type_map and any type_dict override belong in provenance.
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
        "A trained DeePMD-kit Deep Potential model loaded via "
        "deepmd.calculator.DP. Provenance records the filename and SHA-256 of "
        "the file actually evaluated (the exported .pt2 under freeze=True, "
        "calculator.py:244-275) and of its source checkpoint, the backend that "
        "deepmd.backend selects from the suffix, the fitting_net type ('ener' "
        "or 'direct_force_ener'), the descriptor type (se_e2_a, DPA-1, DPA-2, "
        "DPA-3, ...), rcut, the type_map and any type_dict override "
        "(calculator.py:284-289), the training data and its functional, the "
        "multi-task head if any, and any charge_spin, fparam or aparam inputs "
        "(calculator.py:337-339). Runs cite the descriptor paper listed in "
        "CITATIONS.bib for the model used, for example DeepPot-SE (Zhang et "
        "al., NeurIPS 31, 4436-4446 (2018)), DPA-1 (npj Comput. Mater. 10, 94 "
        "(2024)), DPA-2 (npj Comput. Mater. 10, 293 (2024)) or DPA-3 (npj "
        "Comput. Mater. (2026), doi:10.1038/s41524-026-02146-2)."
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
        "(deepmd/pt/model/model/ener_model.py:92-93). With a 'direct_force_ener' "
        "fitting they are the predicted dforce (ener_model.py:98-99) and are "
        "not gradients of E_tot."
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
        "compression-positive Stress. Only an 'ener' fitting populates this "
        "node, with the virial as the cell derivative of the energy "
        "(deepmd/pt/model/model/ener_model.py:94-95). A 'direct_force_ener' "
        "model forms no virial, DeepEval fills it with NaN "
        "(deepmd/pt/infer/deep_eval.py:819-827), and no Stress is served. DP "
        "forms stress only for a cell with a periodic direction "
        "(calculator.py:316-319,365-366), so Stress is served only for a "
        "periodic cell."
    ),
)


DEEPMD_KIT_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="deepmd-kit",
    discretization_choices={
        "model_sha256_and_backend": (
            "SHA-256 of the evaluated file (the .pt2 under freeze=True) and of "
            "its source checkpoint, and the backend deepmd.backend selects from "
            "the file suffix."
        ),
        "head_and_conditioning": (
            "Multi-task head selection. Separately, any atoms.info charge_spin, "
            "fparam and aparam values, used only by models trained with them "
            "(deepmd/calculator.py:337-339)."
        ),
        "fitting_type": (
            "fitting_net type: 'ener' gives conservative forces and the virial, "
            "'direct_force_ener' gives directly predicted forces and no Stress "
            "(deepmd/pt/model/model/ener_model.py:92-99)."
        ),
        "precision": "float32 vs float64 inference precision and CPU/CUDA device.",
    },
    notes=(
        "Single evaluation of DeepPot.eval() via deepmd.calculator.DP "
        "computing TotalEnergy and Forces, plus the virial and symmetrized "
        "Stress for an 'ener' fitting on a periodic cell."
    ),
)
