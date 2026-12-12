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
  Forces           atoms.get_forces() (sevenn/nn/force_output.py:177-195)          eV/A -> eV/A
  Stress           atoms.get_stress() (sevenn/calculator.py:198-202)               tensile eV/A^3 -> eV/A^3

Conventions pinned by this module:
  * Forces. The calculator's model installs ForceStressOutputFromEdge as its
    force_output (sevenn/model_build.py:21,615). It differentiates the energy
    with respect to the edge vectors and sums the edge gradients onto atoms,
    F_i = -dE/dr_i (force_output.py:177-195). The forces are conservative.
  * Stress sign and order. ForceStressOutputFromEdge stores KEY.PRED_STRESS
    as -(1/V) dE/d(strain) in eV/A^3 (force_output.py:197-237). That is
    compression-positive, in the order (xx, yy, zz, xy, yz, zx).
    SevenNetCalculator.output_to_results() negates it and takes the
    components [0, 1, 2, 4, 5, 3] (sevenn/calculator.py:198-202). The result
    is tensile-positive in ASE Voigt order (xx, yy, zz, yz, xz, xy). The
    map's Stress is compression-positive, so the served value is
    atoms.get_stress() times -1.
  * Stress uses the box volume. The graph takes KEY.CELL_VOLUME from
    atoms.cell.volume whatever atoms.pbc says (sevenn/train/dataload.py:121).
    With no cell the zero volume is clamped to 1e-3 A^3
    (force_output.py:227-234). With a cell and any non-periodic direction,
    for example a molecule in a box or a slab, the virial is divided by the
    full box volume and has no bulk meaning. Stress is served only when
    atoms.pbc is True in all three directions.
  * Modal. A multi-task model raises without a modal (calculator.py:159-170).
    The modal selects the training data set, and so its DFT settings:
    functional, Hubbard U and PAW set. It does not always change the
    functional. The 7net-mf-ompa modals mpa and omat24 are both PBE(+U), and
    pretrained.md notes that tasks at the same fidelity can differ through
    their computational protocols.
  * Dispersion. SevenNetCalculator returns energies without dispersion.
    SevenNetD3Calculator (calculator.py:236-314) sums it with a Grimme D3
    calculator, by default damping_type='damp_bj', functional_name='pbe',
    vdw_cutoff=9000 bohr^2 and cn_cutoff=1600 bohr^2 (lines 247-250), which
    adds D3 to energy, forces and stress. The odac23 task of 7net-omni is
    trained on PBE-D3 data, so D3 on top of it counts dispersion twice.
  * Default model. With no model argument SevenNetCalculator loads 7net-0
    (calculator.py:31), which resolves to SevenNet_0__11Jul2024
    (sevenn/util.py:270-275). Provenance records the resolved name.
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
        "potential": "sevenn.calculator.SevenNetCalculator(model=..., modal=..., device=...) (sevenn/calculator.py:20-233), or SevenNetD3Calculator (calculator.py:236-314) for added D3",
    },
    notes=(
        "A trained SevenNet E(3)-equivariant graph neural network potential "
        "loaded through sevenn.calculator.SevenNetCalculator, for example "
        "7net-omni (the model upstream recommends), 7net-mf-ompa, 7net-omat, "
        "7net-l3i5, 7net-0 (the default when no model is given, resolved to "
        "SevenNet_0__11Jul2024) or a locally trained checkpoint. Provenance "
        "records the resolved model name and the SHA-256 of the checkpoint "
        "file actually loaded, the modal of a multi-task model "
        "(sevenn/calculator.py:159-170), the calculator class "
        "(SevenNetCalculator or SevenNetD3Calculator, and for D3 the "
        "damping_type, functional_name, vdw_cutoff and cn_cutoff, "
        "calculator.py:247-250), the kernel flags enable_cueq, enable_flash "
        "and enable_oeq and the SEVENNET_ENABLE_CUEQ, SEVENNET_ENABLE_FLASH "
        "and SEVENNET_ENABLE_OEQ environment variables that also switch them "
        "on (calculator.py:35-37,88-90), and the device."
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
        "reference of that data: code, functional, Hubbard U and "
        "pseudopotentials. SevenNet applies no MP2020 correction to its output. The modal of a "
        "multi-task model selects one such data set. SevenNetCalculator "
        "returns E_tot without dispersion. SevenNetD3Calculator adds Grimme D3 "
        "(BJ damping and PBE parameters by default, calculator.py:236-314), "
        "and the odac23 task already contains D3. Never subtract energies "
        "from different checkpoints, modals or calculator classes."
    ),
)


SEVENNET_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="sevennet",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via SevenNetCalculator (conservative F_i = -dE/dr_i from edge gradients in ForceStressOutputFromEdge, sevenn/nn/force_output.py:177-195, built at model_build.py:615, eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F_i = -dE/dr_i in eV/A. "
        "ForceStressOutputFromEdge, which the calculator's model installs as "
        "force_output (sevenn/model_build.py:21,615), differentiates the "
        "energy with respect to the edge vectors and sums the edge gradients "
        "onto atoms (sevenn/nn/force_output.py:177-195). The energy depends "
        "on positions only through the edge vectors, so the forces are "
        "conservative."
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
        "xz, xy). ForceStressOutputFromEdge (sevenn/nn/force_output.py:197-237) "
        "emits KEY.PRED_STRESS as compression-positive -(1/V) dE/d(eps) in "
        "order (xx, yy, zz, xy, yz, zx). SevenNetCalculator.output_to_results() "
        "(sevenn/calculator.py:198-202) applies -output[KEY.PRED_STRESS] and "
        "reorders [[0, 1, 2, 4, 5, 3]] to tensile-positive ASE Voigt. Negate "
        "atoms.get_stress() by -1 to match the map's compression-positive "
        "Stress. V is the box volume for any cell (sevenn/train/dataload.py:121). "
        "Served only when atoms.pbc is True in all three directions. With no "
        "cell the zero volume is clamped to 1e-3 A^3 (force_output.py:227-234). "
        "With a cell and any non-periodic direction the stress is divided by "
        "the box volume and has no bulk meaning."
    ),
)


SEVENNET_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="sevennet",
    discretization_choices={
        "model_and_modal": (
            "Resolved model name and SHA-256 of the checkpoint file loaded, "
            "plus the modal of a multi-task model (sevenn/calculator.py:159-170), "
            "which selects the training data set and so its DFT settings "
            "(functional, Hubbard U and PAW set)."
        ),
        "calculator_and_dispersion": (
            "SevenNetCalculator (no dispersion) or SevenNetD3Calculator with "
            "its damping_type, functional_name, vdw_cutoff and cn_cutoff "
            "(sevenn/calculator.py:236-314)."
        ),
        "kernel_backend": (
            "Optional equivariant kernel flags enable_cueq, enable_flash, or "
            "enable_oeq (sevenn/calculator.py:35-37), also switched on by the "
            "SEVENNET_ENABLE_* environment variables (lines 88-90)."
        ),
        "precision": (
            "float32, fixed by SevenNetCalculator (sevenn/util.py:174-176), "
            "on CPU or CUDA."
        ),
    },
    notes=(
        "One forward and backward pass of SevenNet through SevenNetCalculator "
        "gives TotalEnergy, conservative Forces and Stress."
    ),
)
