"""The thermoset-continuum Domain descriptor."""
from __future__ import annotations

from omai.map_data import Domain
from omai.thermoset_continuum import representation as tc_rep
from omai.thermoset_continuum.operator import EDGES, NODES

SYMBOLS: dict[str, str] = {
    "CureRate": r"r_{\mathrm{cure}}",
    "SpecificCureEnthalpy": r"\Delta H_{\mathrm{res}}",
    "SpecificHeatCapacityConstantP": r"c_{p,\mathrm{mass}}",
    "DynamicViscosity": r"\eta_{\mathrm{dyn}}",
    "ComplexViscosityMagnitude": r"|\eta^*|",
    "GelationTime": r"t_{\mathrm{gel}}",
    "ProcessOutlife": r"t_{\mathrm{outlife}}",
    "LinearThermalExpansion": r"\alpha_L",
    "LaminaThermalStress": r"\sigma_{22}",
    "FlexuralModulus": r"E_{\mathrm{flex}}",
    "StorageModulus[dma_mode=tensile]": r"E'",
    "LossModulus[dma_mode=tensile]": r"E''",
    "LossFactor[dma_mode=tensile]": r"\tan\delta_t",
    "StorageModulus[dma_mode=flexural]": r"E'_{\mathrm{flex}}",
    "LossModulus[dma_mode=flexural]": r"E''_{\mathrm{flex}}",
    "LossFactor[dma_mode=flexural]": r"\tan\delta_f",
    "StorageModulus[dma_mode=shear]": r"G'",
    "LossModulus[dma_mode=shear]": r"G''",
    "LossFactor[dma_mode=shear]": r"\tan\delta_s",
    "ThermalDiffusivity": r"a_{\mathrm{th}}",
}

THERMOSET_CONTINUUM = Domain(
    name="thermoset_continuum",
    nodes=NODES,
    edges=EDGES,
    symbols=SYMBOLS,
    param_promotions=(),
    tiers=(),
    representation_package=tc_rep,
)
