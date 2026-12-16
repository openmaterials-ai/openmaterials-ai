"""The electronic-transport Domain descriptor."""
from __future__ import annotations

from omai.electronic_transport import representation as et_rep
from omai.electronic_transport.operator import EDGES, NODES
from omai.map_data import Domain

SYMBOLS: dict[str, str] = {
    "StaticDielectricTensor": r"\varepsilon_0",
    "ElectricalConductivity[carrier=electronic]": r"\sigma_{el}",
    "SeebeckCoefficient": r"S",
    "ElectronicThermalConductivity": r"\kappa_e",
    "CarrierMobility": r"\mu_e",
    "BallisticConductance": r"G_{bal}",
    "JunctionCurrent": r"I_{junc}",
}

ELECTRONIC_TRANSPORT = Domain(
    name="electronic_transport",
    nodes=NODES,
    edges=EDGES,
    symbols=SYMBOLS,
    param_promotions=(),
    tiers=(
        (
            "Electronic transport",
            "Electronic density of states, ab-initio carrier scattering "
            "transport (conductivity, Seebeck, electronic thermal "
            "conductivity, mobility), coherent Landauer-Buttiker ballistic "
            "conductance, and finite-bias NEGF junction current.",
        ),
    ),
    representation_package=et_rep,
)
