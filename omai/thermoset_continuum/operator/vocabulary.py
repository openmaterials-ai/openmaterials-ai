"""Formula symbols of the thermoset-continuum nodes."""
from __future__ import annotations

from omai.operator.vocabulary import register_space_symbols

register_space_symbols({
    "CureRate": {"r_{cure}"},
    "SpecificCureEnthalpy": {r"\Delta H_{res}"},
    "SpecificHeatCapacityConstantP": {"c_{p,mass}"},
    "DynamicViscosity": {r"\eta_{dyn}"},
    "ComplexViscosityMagnitude": {r"\eta^*_{mag}"},
    "GelationTime": {"t_{gel}"},
    "ProcessOutlife": {"t_{outlife}"},
    "LinearThermalExpansion": {r"\alpha_{L,cte}"},
    "LaminaThermalStress": {
        r"\sigma_{22,lam}", "k_{ply}", "N_{ply}", "i_{clt}", "j_{clt}", "z_{ply}", "z_{lo}", "z_{hi}",
        r"\bar{Q}", "q_{th}", r"\varepsilon_{free,glob}",
        "A_{clt}", "B_{clt}", "D_{clt}", "N_{th}", "M_{th}",
    },
    "FlexuralModulus": {"E_{flex}", "L_{span}", "m_{slope}", "b_{spec}", "h_{spec}"},
    "StorageModulus[dma_mode=tensile]": {"E'_{dma}"},
    "LossModulus[dma_mode=tensile]": {"E''_{dma}"},
    "LossFactor[dma_mode=tensile]": {r"\tan\delta_{tensile}"},
    "StorageModulus[dma_mode=flexural]": {"E'_{flex}"},
    "LossModulus[dma_mode=flexural]": {"E''_{flex}"},
    "LossFactor[dma_mode=flexural]": {r"\tan\delta_{flexural}"},
    "StorageModulus[dma_mode=shear]": {"G'_{dma}"},
    "LossModulus[dma_mode=shear]": {"G''_{dma}"},
    "LossFactor[dma_mode=shear]": {r"\tan\delta_{shear}"},
    "ThermalDiffusivity": {"a_{th}"},
})
