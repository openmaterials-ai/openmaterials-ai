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

Convention traps pinned by this module:
  * Virial vs ASE Stress sign: DeepPot.eval() (deepmd/calculator.py:340-353)
    returns a 3x3 virial tensor in eV stored in results['virial']. DP.calculate()
    (calculator.py:356-364) computes symmetrized tensile-positive stress
    stress = -0.5 * (virial + virial.T) / atoms.get_volume() in eV/A^3 and
    reorders to ASE Voigt stress.flat[[0, 4, 8, 5, 2, 1]] (xx, yy, zz, yz, xz,
    xy). Negate atoms.get_stress() by -1 for the map's compression-positive
    Stress (equivalently +0.5 * (virial + virial.T) / V).
  * Multi-backend artifacts and multi-task head: DeePMD-kit v3 supports
    PyTorch (.pt/.pth), TensorFlow (.pb), JAX, and Paddle backends. Multi-task
    DPA models select a DFT reference branch via head, which changes the
    reference functional and energy zero and must be recorded in provenance.
  * Frame conditioning: DP.calculate() (deepmd/calculator.py:337-339) passes
    atoms.info['fparam'], atoms.info['aparam'], and atoms.info['charge_spin']
    into DeepPot.eval(), so charge and spin multiplicity belong in provenance
    whenever conditioned models are used.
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
        "Record the model filename and SHA-256, backend, multi-task head (if "
        "applicable), and any charge_spin / fparam / aparam conditioning "
        "(deepmd/calculator.py:337-339) in provenance."
    ),
)


DEEPMD_KIT_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="deepmd-kit",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via deepmd.calculator.DP (deepmd/calculator.py:348-350; eV per cell)",
    },
    notes=(
        "Predicted total potential energy in eV per cell (free_energy equals "
        "energy in deepmd/calculator.py:348-350). The absolute energy zero is "
        "fixed by the trained checkpoint and multi-task head; never subtract "
        "energies across distinct checkpoints or DFT reference heads."
    ),
)


DEEPMD_KIT_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="deepmd-kit",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via deepmd.calculator.DP (deepmd/calculator.py:351; eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F = -dE/dr in eV/A returned by "
        "DeepPot.eval() and surfaced as results['forces'] in "
        "deepmd/calculator.py:351."
    ),
)


DEEPMD_KIT_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="deepmd-kit",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via deepmd.calculator.DP (deepmd/calculator.py:356-364 computes tensile-positive -0.5*(virial+virial.T)/V in ASE Voigt [0,4,8,5,2,1], eV/A^3; negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy). SIGN CHAIN: DeepPot.eval() returns a 3x3 virial tensor in eV "
        "(deepmd/calculator.py:352-353). DP.calculate() (lines 356-364) "
        "computes stress = -0.5 * (virial + virial.T) / atoms.get_volume() "
        "(tensile-positive Cauchy stress) and packs stress.flat[[0, 4, 8, 5, "
        "2, 1]] for ASE. Negate atoms.get_stress() by -1 to match the map's "
        "compression-positive Stress."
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
        "precision": "float32 vs float64 inference precision and CPU/CUDA device.",
    },
    notes=(
        "Single evaluation of DeepPot.eval() via deepmd.calculator.DP "
        "computing TotalEnergy, Forces, virial, and symmetrized Stress."
    ),
)
