"""Per-code adapter specs for the DFT ground-state domain.

Each submodule holds the SpaceRepresentationSpec and OperatorRepresentationSpec
instances for one code (QE first; pymatgen joined with the 2026-07-09 scan).
All instances are constructed against the shared operator DAG in
`omai.dft_ground_state.operator`, so cross-code agreement is checked at the
operator level (per Principle 7).

Re-exports the per-code spec instances for convenience; the canonical location
is the corresponding submodule (e.g. `omai.dft_ground_state.representation.qe`).
"""

from omai.dft_ground_state.representation.qe import (
    QE_FORCES,
    QE_SOLVE_GROUND_STATE,
    QE_STRESS,
    QE_STRUCTURE,
    QE_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.pymatgen import (
    PYMATGEN_COMPUTE_MAGNETIC_MOMENTS,
    PYMATGEN_MAGNETIC_MOMENT,
    PYMATGEN_STRESS,
    PYMATGEN_STRUCTURE,
    PYMATGEN_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.mace import (
    MACE_FORCES,
    MACE_POTENTIAL,
    MACE_SOLVE_GROUND_STATE,
    MACE_STRESS,
    MACE_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.matgl import (
    MATGL_FORCES,
    MATGL_MAGNETIC_MOMENT,
    MATGL_POTENTIAL,
    MATGL_SOLVE_GROUND_STATE,
    MATGL_STRESS,
    MATGL_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.fairchem import (
    FAIRCHEM_FORCES,
    FAIRCHEM_POTENTIAL,
    FAIRCHEM_SOLVE_GROUND_STATE,
    FAIRCHEM_STRESS,
    FAIRCHEM_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.vasp import (
    VASP_BAND_GAP,
    VASP_COMPUTE_BAND_GAP,
    VASP_COMPUTE_FORCES_HF,
    VASP_COMPUTE_STRESS_CELL,
    VASP_FORCES,
    VASP_MAGNETIC_MOMENT,
    VASP_SOLVE_GROUND_STATE,
    VASP_STRESS,
    VASP_STRUCTURE,
    VASP_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.mp_api import (
    MP_API_BAND_GAP,
    MP_API_MAGNETIC_MOMENT,
    MP_API_STRUCTURE,
)
from omai.dft_ground_state.representation.gpumd import (
    GPUMD_POTENTIAL_ENERGY_FIT_ERROR,
    GPUMD_POTENTIAL_FORCE_FIT_ERROR,
    GPUMD_POTENTIAL_VIRIAL_FIT_ERROR,
)
from omai.dft_ground_state.representation.allegro import (
    ALLEGRO_FORCES,
    ALLEGRO_POTENTIAL,
    ALLEGRO_POTENTIAL_ENERGY_FIT_ERROR,
    ALLEGRO_POTENTIAL_FORCE_FIT_ERROR,
    ALLEGRO_SOLVE_GROUND_STATE,
    ALLEGRO_STRESS,
    ALLEGRO_TOTAL_ENERGY,
)

from omai.dft_ground_state.representation.cp2k import (
    CP2K_BAND_GAP,
    CP2K_COMPUTE_BAND_GAP,
    CP2K_COMPUTE_FORCES_HF,
    CP2K_COMPUTE_STRESS_CELL,
    CP2K_FORCES,
    CP2K_MAGNETIC_MOMENT,
    CP2K_SOLVE_GROUND_STATE,
    CP2K_STRESS,
    CP2K_STRUCTURE,
    CP2K_TOTAL_ENERGY,
)
from omai.dft_ground_state.representation.deepmd_kit import (
    DEEPMD_KIT_FORCES,
    DEEPMD_KIT_POTENTIAL,
    DEEPMD_KIT_SOLVE_GROUND_STATE,
    DEEPMD_KIT_STRESS,
    DEEPMD_KIT_TOTAL_ENERGY,
)

from omai.dft_ground_state.representation.abinit import (
    ABINIT_BAND_GAP,
    ABINIT_COMPUTE_BAND_GAP,
    ABINIT_COMPUTE_FORCES_HF,
    ABINIT_COMPUTE_STRESS_CELL,
    ABINIT_FORCES,
    ABINIT_SOLVE_GROUND_STATE,
    ABINIT_STRESS,
    ABINIT_STRUCTURE,
    ABINIT_TOTAL_ENERGY,
)

from omai.dft_ground_state.representation.chgnet import (
    CHGNET_FORCES,
    CHGNET_POTENTIAL,
    CHGNET_SOLVE_GROUND_STATE,
    CHGNET_STRESS,
    CHGNET_TOTAL_ENERGY,
)

from omai.dft_ground_state.representation.sevennet import (
    SEVENNET_FORCES,
    SEVENNET_POTENTIAL,
    SEVENNET_SOLVE_GROUND_STATE,
    SEVENNET_STRESS,
    SEVENNET_TOTAL_ENERGY,
)

__all__ = [
    "QE_FORCES",
    "QE_SOLVE_GROUND_STATE",
    "QE_STRESS",
    "QE_STRUCTURE",
    "QE_TOTAL_ENERGY",
    "PYMATGEN_COMPUTE_MAGNETIC_MOMENTS",
    "PYMATGEN_MAGNETIC_MOMENT",
    "PYMATGEN_STRESS",
    "PYMATGEN_STRUCTURE",
    "PYMATGEN_TOTAL_ENERGY",
    "MACE_FORCES",
    "MACE_POTENTIAL",
    "MACE_SOLVE_GROUND_STATE",
    "MACE_STRESS",
    "MACE_TOTAL_ENERGY",
    "MATGL_FORCES",
    "MATGL_MAGNETIC_MOMENT",
    "MATGL_POTENTIAL",
    "MATGL_SOLVE_GROUND_STATE",
    "MATGL_STRESS",
    "MATGL_TOTAL_ENERGY",
    "FAIRCHEM_FORCES",
    "FAIRCHEM_POTENTIAL",
    "FAIRCHEM_SOLVE_GROUND_STATE",
    "FAIRCHEM_STRESS",
    "FAIRCHEM_TOTAL_ENERGY",
    "VASP_BAND_GAP",
    "VASP_COMPUTE_BAND_GAP",
    "VASP_COMPUTE_FORCES_HF",
    "VASP_COMPUTE_STRESS_CELL",
    "VASP_FORCES",
    "VASP_MAGNETIC_MOMENT",
    "VASP_SOLVE_GROUND_STATE",
    "VASP_STRESS",
    "VASP_STRUCTURE",
    "VASP_TOTAL_ENERGY",
    "MP_API_BAND_GAP",
    "MP_API_MAGNETIC_MOMENT",
    "MP_API_STRUCTURE",
    "GPUMD_POTENTIAL_ENERGY_FIT_ERROR",
    "GPUMD_POTENTIAL_FORCE_FIT_ERROR",
    "GPUMD_POTENTIAL_VIRIAL_FIT_ERROR",
    "ALLEGRO_FORCES",
    "ALLEGRO_POTENTIAL",
    "ALLEGRO_POTENTIAL_ENERGY_FIT_ERROR",
    "ALLEGRO_POTENTIAL_FORCE_FIT_ERROR",
    "ALLEGRO_SOLVE_GROUND_STATE",
    "ALLEGRO_STRESS",
    "ALLEGRO_TOTAL_ENERGY",
    "CP2K_BAND_GAP",
    "CP2K_COMPUTE_BAND_GAP",
    "CP2K_COMPUTE_FORCES_HF",
    "CP2K_COMPUTE_STRESS_CELL",
    "CP2K_FORCES",
    "CP2K_MAGNETIC_MOMENT",
    "CP2K_SOLVE_GROUND_STATE",
    "CP2K_STRESS",
    "CP2K_STRUCTURE",
    "CP2K_TOTAL_ENERGY",
    "ABINIT_BAND_GAP",
    "ABINIT_COMPUTE_BAND_GAP",
    "ABINIT_COMPUTE_FORCES_HF",
    "ABINIT_COMPUTE_STRESS_CELL",
    "ABINIT_FORCES",
    "ABINIT_SOLVE_GROUND_STATE",
    "ABINIT_STRESS",
    "ABINIT_STRUCTURE",
    "ABINIT_TOTAL_ENERGY",
    "CHGNET_FORCES",
    "CHGNET_POTENTIAL",
    "CHGNET_SOLVE_GROUND_STATE",
    "CHGNET_STRESS",
    "CHGNET_TOTAL_ENERGY",
    "DEEPMD_KIT_FORCES",
    "DEEPMD_KIT_POTENTIAL",
    "DEEPMD_KIT_SOLVE_GROUND_STATE",
    "DEEPMD_KIT_STRESS",
    "DEEPMD_KIT_TOTAL_ENERGY",
    "SEVENNET_FORCES",
    "SEVENNET_POTENTIAL",
    "SEVENNET_SOLVE_GROUND_STATE",
    "SEVENNET_STRESS",
    "SEVENNET_TOTAL_ENERGY",
]
