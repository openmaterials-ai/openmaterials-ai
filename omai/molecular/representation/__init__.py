"""Per-code adapter specs for the molecular domain.

Three representations: orca (proprietary molecular quantum chemistry), pyscf
(Apache-2.0 molecular quantum chemistry with native CUDA gpu4pyscf), and openmm
(classical force-field MD). Each attaches specs to pre-existing nodes as well as
the molecular nodes; build_codes discovers every SpaceRepresentationSpec
module-level object in this package.
"""

from omai.molecular.representation.orca import (
    ORCA_TOTAL_ENERGY,
    ORCA_FORCES,
    ORCA_HOMO_LUMO_GAP,
    ORCA_REACTION_BARRIER,
    ORCA_COMPUTE_HOMO_LUMO_GAP,
    ORCA_COMPUTE_REACTION_BARRIER,
    ORCA_COMPUTE_BOND_DISSOCIATION,
)
from omai.molecular.representation.pyscf import (
    PYSCF_TOTAL_ENERGY,
    PYSCF_FORCES,
    PYSCF_HOMO_LUMO_GAP,
    PYSCF_BOND_DISSOCIATION_ENERGY,
    PYSCF_MOLECULAR_FREQUENCY,
    PYSCF_REACTION_BARRIER,
    PYSCF_REACTION_ENERGY,
    PYSCF_COMPUTE_HOMO_LUMO_GAP,
    PYSCF_COMPUTE_MOLECULAR_FREQUENCIES,
    PYSCF_COMPUTE_BOND_DISSOCIATION,
    PYSCF_COMPUTE_REACTION_BARRIER,
    PYSCF_COMPUTE_REACTION_ENERGY,
)
from omai.molecular.representation.openmm import (
    OPENMM_TRAJECTORY,
    OPENMM_TEMPERATURE,
    OPENMM_PRESSURE,
    OPENMM_TOTAL_ENERGY,
)

__all__ = [
    "ORCA_TOTAL_ENERGY",
    "ORCA_FORCES",
    "ORCA_HOMO_LUMO_GAP",
    "ORCA_REACTION_BARRIER",
    "ORCA_COMPUTE_HOMO_LUMO_GAP",
    "ORCA_COMPUTE_REACTION_BARRIER",
    "ORCA_COMPUTE_BOND_DISSOCIATION",
    "PYSCF_TOTAL_ENERGY",
    "PYSCF_FORCES",
    "PYSCF_HOMO_LUMO_GAP",
    "PYSCF_BOND_DISSOCIATION_ENERGY",
    "PYSCF_MOLECULAR_FREQUENCY",
    "PYSCF_REACTION_BARRIER",
    "PYSCF_REACTION_ENERGY",
    "PYSCF_COMPUTE_HOMO_LUMO_GAP",
    "PYSCF_COMPUTE_MOLECULAR_FREQUENCIES",
    "PYSCF_COMPUTE_BOND_DISSOCIATION",
    "PYSCF_COMPUTE_REACTION_BARRIER",
    "PYSCF_COMPUTE_REACTION_ENERGY",
    "OPENMM_TRAJECTORY",
    "OPENMM_TEMPERATURE",
    "OPENMM_PRESSURE",
    "OPENMM_TOTAL_ENERGY",
]
