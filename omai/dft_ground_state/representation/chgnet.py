r"""CHGNet (Crystal Hamiltonian Graph Neural Network) adapter specs.

Anchored in ``scans/chgnet.json`` (primary source: ``CederGroupHub/chgnet``
tag ``v0.4.2``, commit ``8d04abc467630b30cd8349c2fe12eeab10f62171`` of
2025-09-22, licensed ``BSD-3-Clause-LBNL`` per ``LICENSE:1-44`` and
``pyproject.toml:8``). Reuses four existing map nodes across Sources and
Ground state plus one ground-state operator spec with zero new nodes and
no new map identities:

  operator Space   CHGNet API                                                       native -> served
  ---------------  ---------------------------------------------------------------  --------------------
  Potential        chgnet.model.CHGNet.load() + CHGNetCalculator                    opaque (.pth.tar)
  TotalEnergy      atoms.get_potential_energy() via CHGNetCalculator (dynamics:168) eV per cell -> eV
  Forces           atoms.get_forces() via CHGNetCalculator (model.py:521-524)       eV/A -> eV/A
  Stress           atoms.get_stress() via CHGNetCalculator (dynamics:69,171)        tensile eV/A^3 -> eV/A^3

Conventions pinned by this module:
  * Intensive and extensive energy. CHGNet.predict_structure() returns eV/atom
    when is_intensive=True (chgnet/model/model.py:536-539). The value includes
    the AtomRef composition energy (model.py:174,356-358,378).
    CHGNetCalculator multiplies by len(structure) (chgnet/model/dynamics.py:166-168),
    so atoms.get_potential_energy() returns extensive eV per simulation cell.
  * Energy reference. The MPtrj checkpoints are trained on energies with the
    MaterialsProject2020Compatibility corrections applied (README.md:220-223).
    These corrections depend on composition, oxidation environment and the
    +U setting. They are not a constant shift. CHGNet E_tot therefore
    includes them and is not a raw Kohn-Sham total energy.
  * Stress unit and sign. BatchedGraph.from_graphs strains the lattice as
    lattice @ (I + strain) (model.py:826-829). model.py:528-534 computes
    +(1/V) dE/d(strain) * 160.21766208, a tensile-positive 3x3 tensor in GPa.
    The constant is the CODATA 2014 GPa per eV/A^3. dataset.py:170-173
    multiplies the compression-positive VASP kbar labels by -0.1, which is
    consistent. CHGNetCalculator (dynamics.py:69,171) multiplies by
    stress_weight = ase.units.GPa and stores a 3x3 tensor in eV/A^3.
    atoms.get_stress() reduces it to ASE Voigt order (xx, yy, zz, yz, xz, xy).
    Both are tensile-positive. The map's Stress is compression-positive, so
    the served value is the CHGNet value times -1.
  * Magnetic moments are not mapped. Both the training labels
    (dataset.py:175-180) and the sitewise readout (model.py:482-487) pass
    through torch.abs(), so CHGNet emits magnitudes |m| in mu_B. The map's
    MagneticMoment node is the signed site moment from which FM and AFM
    ordering is read. A magnitude would make an antiferromagnet read as a
    ferromagnet.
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


CHGNET_POTENTIAL = SpaceRepresentationSpec(
    space=POTENTIAL,
    representation_name="chgnet",
    code_api={
        "potential": "chgnet.model.CHGNet.load(model_name='0.3.0') wrapped by chgnet.model.dynamics.CHGNetCalculator (chgnet/model/model.py:690-744, chgnet/model/dynamics.py:58-117)",
    },
    notes=(
        "A trained CHGNet graph neural network checkpoint wrapped as an ASE "
        "CHGNetCalculator. The pretrained checkpoints ship under "
        "chgnet/pretrained/ with no per-file notice, so the repository "
        "LICENSE (BSD-3-Clause-LBNL) covers them. CHGNet.load() maps three "
        "names to files (model.py:717-724). "
        "'0.3.0' is the default: chgnet_0.3.0_e29f68s314m37.pth.tar, "
        "atom_graph_cutoff=6 A, bond_graph_cutoff=3 A, cutoff_coeff=8, "
        "composition_model='MPtrj', mlp_out_bias=False. "
        "'0.2.0' is chgnet_0.2.0_e30f77s348m32.pth.tar, atom_graph_cutoff=5 A, "
        "bond_graph_cutoff=3 A, cutoff_coeff=5, composition_model='MPtrj', "
        "mlp_out_bias=True (model.py:730-733). "
        "'r2scan' is chgnet_r2scan_transfer_learning_e15f36s161m23.pth.tar, "
        "atom_graph_cutoff=6 A, bond_graph_cutoff=3 A, cutoff_coeff=8, "
        "composition_model='MP-r2SCAN'. "
        "Provenance records model_name or the SHA-256 of a fine-tuned "
        "checkpoint (with its base checkpoint), composition_model, "
        "atom_graph_cutoff, bond_graph_cutoff, cutoff_coeff, mlp_out_bias, "
        "is_intensive, stress_weight, on_isolated_atoms (dynamics.py:70,105), "
        "the CHGNet package version (v0.4.2), and device and dtype. "
        "CrystalGraph uses TORCH_DTYPE = torch.float32 "
        "(chgnet/graph/crystalgraph.py:12). "
        "CHGNet is pretrained on MPtrj, built from the September 2022 Materials "
        "Project GGA/GGA+U MPRelaxSet calculations with "
        "MaterialsProject2020Compatibility corrections (README.md:220-223,236, "
        "Deng 2023). The 0.3.0 weights date from 2023-10-22 "
        "(chgnet/pretrained/0.3.0/README.md). The r2scan weights date from "
        "2025-09-21 and are 0.3.0 fine-tuned on MP-r2SCAN "
        "(chgnet/pretrained/r2scan/README.md). Runs with r2scan cite "
        "X. Huang et al., npj Computational Materials 11, 313 (2025), "
        "doi:10.1038/s41524-025-01796-y. README.md:237 binds users of the "
        "MPtrj dataset to the Materials Project terms of use. That line "
        "concerns the dataset and sets no terms for the weights."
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
        "Predicted total potential energy in eV per simulation cell. It "
        "includes the AtomRef composition energy (model.py:174,356-358,378). "
        "CHGNetCalculator sets free_energy equal to energy (dynamics.py:178). "
        "CHGNet.predict_structure() divides the energy by atoms_per_graph when "
        "model.is_intensive is True and returns eV/atom (model.py:536-539). "
        "CHGNetCalculator multiplies by len(structure) and returns eV per cell "
        "(dynamics.py:166-168). "
        "The MPtrj checkpoints (0.3.0, 0.2.0) are trained on GGA/GGA+U energies "
        "corrected with MaterialsProject2020Compatibility (README.md:220-223). "
        "These are per-atom anion corrections and GGA+U corrections that depend "
        "on composition, oxide type and the +U setting. They are not a constant "
        "energy zero. CHGNet E_tot therefore includes the MP2020 corrections "
        "and is not a raw Kohn-Sham total energy. "
        "MaterialsProject2020Compatibility puts a VASP energy computed with "
        "the MPRelaxSet PAW settings on the CHGNet scale. Only those absolute "
        "energies are comparable. Other codes, QE included, compare with "
        "CHGNet through energy differences. The r2scan checkpoint is trained "
        "on MP-r2SCAN energies. "
        "Never subtract energies from different checkpoints."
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
        "Per-atom Cartesian forces F = -dE/dr in eV/A. PyTorch automatic "
        "differentiation acts on the total cell energy before the intensive "
        "normalization (chgnet/model/model.py:521-524). The AtomRef "
        "composition energy depends only on species counts, so the forces "
        "are conservative gradients of the full energy."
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
        "Cell-averaged stress in eV/A^3 in ASE Voigt order (xx, yy, zz, yz, "
        "xz, xy). LAMMPS uses a different order (xx, yy, zz, xy, xz, yz). "
        "BatchedGraph.from_graphs strains the lattice as lattice @ (I + strain) "
        "(model.py:826-829). model.py:528-534 computes prediction['s'] = "
        "+(1/V) dE/d(strain) * 160.21766208, a full 3x3 tensile-positive "
        "tensor in GPa. The constant is the CODATA 2014 conversion from eV/A^3 "
        "to GPa. chgnet/data/dataset.py:170-173 multiplies the "
        "compression-positive VASP kbar labels by -0.1, which gives the same "
        "tensile-positive GPa. CHGNetCalculator multiplies by stress_weight = "
        "ase.units.GPa (dynamics.py:69,171). In ASE default units this is the "
        "CODATA 2014 value and cancels 160.21766208 to float precision. A "
        "conversion with CODATA 2018 (160.2176634) differs by about 8e-9 "
        "relative. The calculator stores a 3x3 tensor in results['stress'], "
        "and atoms.get_stress() reduces it to ASE Voigt-6. Both model.py and "
        "CHGNetCalculator are tensile-positive. The map's Stress is "
        "compression-positive, so the served value is the CHGNet value times -1."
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
        "One forward and backward pass of CHGNet through CHGNetCalculator gives "
        "TotalEnergy, conservative Forces and tensile Stress. CHGNet's Trainer "
        "(chgnet/trainer/trainer.py:811,825,839,863) reports MAE, not RMSE, so "
        "no held-out RMSE fit-error node is mapped."
    ),
)
