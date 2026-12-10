r"""CHGNet (Crystal Hamiltonian Graph Neural Network) adapter specs.

Anchored in ``scans/chgnet.json`` (primary source: ``CederGroupHub/chgnet``
tag ``v0.4.2``, commit ``8d04abc467630b30cd8349c2fe12eeab10f62171`` of
2025-09-22, licensed ``BSD-3-Clause-LBNL`` per ``LICENSE:1-44`` and
``pyproject.toml:8``). Reuses five existing map nodes across Sources and
Ground state plus one ground-state operator spec with zero new nodes and
no new map identities:

  operator Space   CHGNet API                                                       native -> served
  ---------------  ---------------------------------------------------------------  --------------------
  Potential        chgnet.model.CHGNet.load() + CHGNetCalculator                    opaque (.pth.tar)
  TotalEnergy      atoms.get_potential_energy() via CHGNetCalculator (dynamics:168) eV per cell -> eV
  Forces           atoms.get_forces() via CHGNetCalculator (model.py:521-524)       eV/A -> eV/A
  Stress           atoms.get_stress() via CHGNetCalculator (dynamics:69,171)        tensile eV/A^3 -> eV/A^3
  MagneticMoment   atoms.get_magnetic_moments() / results['magmoms'] (model:484)    |m| mu_B -> mu_B

Convention traps pinned by this module:
  * Intensive vs extensive energy: CHGNet.predict_structure() returns eV/atom
    when is_intensive=True (chgnet/model/model.py:536-539) plus the AtomRef
    composition shift (model.py:174,356-358,378), whereas CHGNetCalculator
    multiplies by len(structure) (chgnet/model/dynamics.py:166-168) so
    atoms.get_potential_energy() returns extensive eV per simulation cell.
  * Stress unit and sign: BatchedGraph.from_graphs strains the lattice via
    lattice @ (I + strain) (model.py:826-829), and model.py:528-534 computes
    +(1/V) dE/d(strain) * 160.21766208 (a tensile-positive 3x3 tensor in GPa
    using CODATA 2014 160.21766208 GPa per eV/A^3, matching dataset.py:170-173
    which multiplies VASP compression-positive kbar by -0.1). CHGNetCalculator
    (dynamics.py:69,171) multiplies by stress_weight = ase.units.GPa (CODATA
    2014 in ASE default units) into a 3x3 tensor in eV/A^3, which
    atoms.get_stress() reduces to ASE Voigt order (xx, yy, zz, yz, xz, xy).
    Both model.py and CHGNetCalculator are tensile-positive, opposite to the
    map's compression-positive Stress (-1 factor).
  * Unsigned magnetic moments: both training labels (dataset.py:175-180) and
    the sitewise readout (model.py:482-487) apply torch.abs(), so CHGNet
    predicts non-negative per-site magnitudes |m| >= 0 in Bohr magnetons
    (mu_B), not signed collinear spin projections.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.edges import solve_ground_state
from omai.dft_ground_state.operator.nodes import (
    FORCES,
    MAGNETIC_MOMENT_STATE,
    STRESS,
    TOTAL_ENERGY,
)
from omai.materials.operator.shared_primitives import POTENTIAL
from omai.representation.adapter import (
    OperatorRepresentationSpec,
    SpaceRepresentationSpec,
)


CHGNET_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="chgnet",
    code_api={
        "potential": "chgnet.model.CHGNet.load(model_name='0.3.0') wrapped by chgnet.model.dynamics.CHGNetCalculator (chgnet/model/model.py:690-744, chgnet/model/dynamics.py:58-117)",
    },
    notes=(
        "A trained CHGNet graph neural network checkpoint wrapped as an ASE "
        "CHGNetCalculator. In-repo pretrained checkpoints ship under "
        "chgnet/pretrained/ with no per-file notice under the repository "
        "LICENSE (BSD-3-Clause-LBNL): '0.3.0' default "
        "(chgnet_0.3.0_e29f68s314m37.pth.tar, atom_graph_cutoff=6 A, "
        "bond_graph_cutoff=3 A, cutoff_coeff=8, composition_model='MPtrj', "
        "mlp_out_bias=False), '0.2.0' (chgnet_0.2.0_e30f77s348m32.pth.tar, "
        "atom_graph_cutoff=5 A, bond_graph_cutoff=3 A, cutoff_coeff=5, "
        "composition_model='MPtrj', mlp_out_bias=True per model.py:730-733), "
        "and 'r2scan' (chgnet_r2scan_transfer_learning_e15f36s161m23.pth.tar, "
        "atom_graph_cutoff=6 A, bond_graph_cutoff=3 A, cutoff_coeff=8, "
        "composition_model='MP-r2SCAN', transfer-learned from 0.3.0). "
        "Provenance must record model_name or fine-tuned checkpoint SHA-256 "
        "(plus base checkpoint if fine-tuned), composition_model, "
        "atom_graph_cutoff, bond_graph_cutoff, cutoff_coeff, mlp_out_bias, "
        "is_intensive, stress_weight, on_isolated_atoms (dynamics.py:70,105), "
        "CHGNet package version (v0.4.2), and device/dtype (CrystalGraph uses "
        "TORCH_DTYPE = torch.float32 in chgnet/graph/crystalgraph.py:12). "
        "MPtrj-pretrained weights encode September 2022 Materials Project "
        "GGA/GGA+U MPRelaxSet calculations with MaterialsProject2020Compatibility "
        "corrections (README.md:220-223,236, Deng 2023)."
    ),
)


CHGNET_TOTAL_ENERGY = SpaceRepresentationSpec(
    space=TOTAL_ENERGY,
    representation_name="chgnet",
    observable_units={"E_tot": "ev"},
    code_api={
        "E_tot": "atoms.get_potential_energy() via CHGNetCalculator (chgnet/model/dynamics.py:166-178, extensive eV per cell)",
    },
    notes=(
        "Predicted total potential energy in eV per simulation cell, including "
        "the AtomRef composition energy shift (model.py:174,356-358,378). "
        "CHGNetCalculator sets free_energy equal to energy (dynamics.py:178). "
        "INTENSIVE TRAP: CHGNet.predict_structure() divides energy by "
        "atoms_per_graph when model.is_intensive is True (model.py:536-539) "
        "and returns eV/atom, whereas CHGNetCalculator multiplies by "
        "len(structure) (dynamics.py:166-168) to emit extensive eV per cell. "
        "Absolute energy zero is fixed by the checkpoint and composition_model "
        "(MPtrj with MP2020 corrections for 0.3.0/0.2.0 vs MP-r2SCAN for "
        "r2scan), so never subtract energies across distinct checkpoints or "
        "DFT functionals."
    ),
)


CHGNET_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="chgnet",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "atoms.get_forces() via CHGNetCalculator (conservative autograd -dE/dr in chgnet/model/model.py:521-524, dynamics.py:169, eV/A)",
    },
    notes=(
        "Per-atom Cartesian forces F = -dE/dr in eV/A computed by PyTorch "
        "automatic differentiation of total cell energy before intensive "
        "normalization (chgnet/model/model.py:521-524). Because the AtomRef "
        "composition shift depends only on species counts, forces are "
        "conservative gradients of the full energy."
    ),
)


CHGNET_STRESS = SpaceRepresentationSpec(
    space=STRESS,
    representation_name="chgnet",
    observable_units={"sigma": "eV_per_A3"},
    code_api={
        "sigma": "atoms.get_stress() via CHGNetCalculator (stress_weight=ase.units.GPa, chgnet/model/dynamics.py:69,171, tensile-positive ASE Voigt 6-vector in eV/A^3, negate by -1 for map compression-positive Stress)",
    },
    notes=(
        "Cell-averaged stress in eV/A^3 via ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy), which differs from LAMMPS order (xx, yy, zz, xy, xz, yz). "
        "UNIT AND SIGN CHAIN: BatchedGraph.from_graphs strains the lattice as "
        "lattice @ (I + strain) (model.py:826-829), and model.py:528-534 "
        "computes prediction['s'] = +(1/V) dE/d(strain) * 160.21766208 as a "
        "full 3x3 tensile-positive tensor in GPa using the CODATA 2014 "
        "eV/A^3-to-GPa constant (matching chgnet/data/dataset.py:170-173, "
        "which multiplies VASP compression-positive kbar labels by -0.1 into "
        "tensile-positive GPa). CHGNetCalculator multiplies by stress_weight = "
        "ase.units.GPa (dynamics.py:69,171, CODATA 2014 in ASE default units, "
        "cancelling 160.21766208 to float precision and differing by ~8e-9 "
        "relative from CODATA 2018 160.2176634 if converted externally) into a "
        "3x3 tensor in results['stress'], which atoms.get_stress() reduces to "
        "ASE Voigt-6. Both model.py and CHGNetCalculator are tensile-positive, "
        "opposite to the map's compression-positive Stress (-1 factor)."
    ),
)


CHGNET_MAGNETIC_MOMENT = SpaceRepresentationSpec(
    space=MAGNETIC_MOMENT_STATE,
    representation_name="chgnet",
    observable_units={"m": "mu_B"},
    code_api={
        "m": "atoms.get_magnetic_moments() / calc.results['magmoms'] via CHGNetCalculator (chgnet/model/model.py:482-487, dynamics.py:170, unsigned per-site |m| in mu_B)",
    },
    notes=(
        "Per-site magnetic moment magnitude |m| in Bohr magnetons (mu_B). "
        "SIGN TRAP: both training labels (chgnet/data/dataset.py:175-180) and "
        "the sitewise readout (chgnet/model/model.py:482-487) apply "
        "torch.abs(), so CHGNet always emits non-negative magnitudes |m| >= 0 "
        "rather than signed collinear spin projections (+m / -m). Collinear "
        "antiferromagnetic or ferrimagnetic sign patterns cannot be read from "
        "results['magmoms'], and cross-code checks against signed DFT site "
        "moments must compare |m_i|."
    ),
)


CHGNET_SOLVE_GROUND_STATE = OperatorRepresentationSpec(
    operator=solve_ground_state,
    representation_name="chgnet",
    discretization_choices={
        "model_name_or_sha256": (
            "Pretrained CHGNet model id ('0.3.0', '0.2.0', 'r2scan') or "
            "SHA-256 of a fine-tuned checkpoint (plus base model if fine-tuned)."
        ),
        "cutoffs_and_composition_model": (
            "atom_graph_cutoff, bond_graph_cutoff, cutoff_coeff, mlp_out_bias, "
            "is_intensive, and AtomRef composition_model ('MPtrj' vs 'MP-r2SCAN')."
        ),
        "stress_weight": (
            "CHGNetCalculator stress_weight (default ase.units.GPa converting "
            "model.py CODATA 2014 GPa output to ASE eV/A^3)."
        ),
        "on_isolated_atoms": (
            "Isolated-atom graph handling ('ignore', 'warn', or 'error', "
            "default 'warn' in chgnet/model/dynamics.py:70,105)."
        ),
        "device_and_dtype": (
            "CPU/CUDA/MPS device and tensor dtype (CrystalGraph defaults to "
            "TORCH_DTYPE = torch.float32 in chgnet/graph/crystalgraph.py:12)."
        ),
    },
    notes=(
        "Single forward/backward pass of CHGNet computing TotalEnergy, "
        "conservative Forces, tensile Stress, and unsigned per-site magnetic "
        "moment magnitudes through CHGNetCalculator. Note that CHGNet's "
        "Trainer (chgnet/trainer/trainer.py:811,825,839,863) reports MAE "
        "rather than RMSE, so held-out RMSE fit-error nodes are not mapped."
    ),
)
