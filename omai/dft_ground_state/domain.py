"""The DFT ground-state Domain descriptor."""
from __future__ import annotations

from omai.map_data import Domain
from omai.dft_ground_state import representation as dft_rep
from omai.dft_ground_state.operator import EDGES, NODES

SYMBOLS: dict[str, str] = {
    "Structure": r"\mathcal{S}",
    "TotalEnergy": r"E_{tot}",
    "Forces": r"F^{at}",
    "Stress": r"\sigma",
    "MagneticMoment": r"m^{spin}",
    "BandGap": r"E_{gap}",
    "PotentialEnergyFitError": r"\epsilon_E",
    "PotentialForceFitError": r"\epsilon_F",
    "PotentialVirialFitError": r"\epsilon_W",
    "CubicLatticeParameter": r"a_{\mathrm{lat}}",
    "VolumePerAtom": r"v_{\mathrm{at}}",
}

DFT_GROUND_STATE = Domain(
    name="dft_ground_state",
    nodes=NODES,
    edges=EDGES,
    symbols=SYMBOLS,
    param_promotions=(),
    tiers=(
        (
            "Ground state",
            "First-principles ground state: the total energy, forces, and "
            "stress a DFT engine computes for a structure under a chosen "
            "potential, the cubic lattice parameter and the volume per atom a "
            "variable-cell relaxation reaches, and the error of a fitted "
            "potential against those "
            "labels.",
        ),
    ),
    representation_package=dft_rep,
)
