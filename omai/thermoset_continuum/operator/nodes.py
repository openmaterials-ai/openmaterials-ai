"""ObservableSpace nodes of the thermoset-continuum domain."""
from __future__ import annotations

from omai.operator.dimensions import (
    DIFFUSIVITY,
    DIMENSIONLESS,
    DYNAMIC_VISCOSITY,
    ENERGY_PER_LENGTH_CUBED,
    FREQUENCY,
    SPECIFIC_ENERGY,
    SPECIFIC_HEAT_CAPACITY,
    THERMAL_EXPANSIVITY,
    TIME,
)
from omai.operator.space import Field, ObservableSpace, Space

CURE_RATE = ObservableSpace(
    name="CureRate",
    fields=(Field("r_cure", FREQUENCY),),
    tier="Cure kinetics",
    description=(
        "Instantaneous thermoset cure rate d alpha / dt (s^-1). Produced by "
        "diffusion-controlled Kamal-Sourour kinetics and measured by baseline-corrected "
        "DSC heat flow normalized by total specific cure enthalpy on the same mass basis."
    ),
)

SPECIFIC_CURE_ENTHALPY = ObservableSpace(
    name="SpecificCureEnthalpy",
    fields=(Field("delta_H_res", SPECIFIC_ENERGY),),
    tier="Cure kinetics",
    description=(
        "Mass-specific reaction heat released during thermoset curing (J/kg; "
        "DSC reports J/g = 1000 J/kg). Requires explicit total vs. residual role, "
        "positive released-heat sign convention, baseline, and specimen mass basis."
    ),
)

SPECIFIC_HEAT_CAPACITY_CONSTANT_P = ObservableSpace(
    name="SpecificHeatCapacityConstantP",
    fields=(Field("c_p_mass", SPECIFIC_HEAT_CAPACITY),),
    tier="Composites",
    description=(
        "Constant-pressure mass-specific heat capacity c_p (J/(kg K)) measured by "
        "DSC (ASTM E1269) on a declared cure state, temperature, and mass basis. "
        "Distinct from per-cell molar QHA and ideal-gas molecular heat capacities."
    ),
)

DYNAMIC_VISCOSITY_NODE = ObservableSpace(
    name="DynamicViscosity",
    fields=(Field("eta_dyn", DYNAMIC_VISCOSITY),),
    tier="Cure kinetics",
    description=(
        "Steady apparent rotational dynamic viscosity (Pa s) at declared shear rate, "
        "temperature, and cure state. Distinct from oscillatory ComplexViscosityMagnitude."
    ),
)

COMPLEX_VISCOSITY_MAGNITUDE = ObservableSpace(
    name="ComplexViscosityMagnitude",
    fields=(Field("eta_star_mag", DYNAMIC_VISCOSITY),),
    tier="Cure kinetics",
    description=(
        "Magnitude |eta*| of oscillatory complex viscosity (Pa s) at declared "
        "angular frequency, linear-viscoelastic strain amplitude, temperature, and state. "
        "Do not assume Cox-Merz equivalence for filled or crosslinking thermosets."
    ),
)

GELATION_TIME = ObservableSpace(
    name="GelationTime",
    fields=(Field("t_gel", TIME),),
    tier="Cure kinetics",
    description=(
        "Isothermal gelation time (s) from initial conversion alpha_0 to gel conversion "
        "alpha_gel or rheological gel criterion (distinguish Winter-Chambon frequency-independent "
        "tan(delta) critical gel from single-frequency G'=G'' crossover)."
    ),
)

PROCESS_OUTLIFE = ObservableSpace(
    name="ProcessOutlife",
    fields=(Field("t_outlife", TIME),),
    tier="Cure kinetics",
    description=(
        "Cumulative ambient-exposure outlife (s) over which neat resin, resin film, "
        "prepreg, or towpreg remains within tack, flow, and staging conversion limits."
    ),
)

LINEAR_THERMAL_EXPANSION = ObservableSpace(
    name="LinearThermalExpansion",
    fields=(Field("alpha_L_cte", THERMAL_EXPANSIVITY),),
    tier="Mechanics",
    description=(
        "Directional linear thermal expansion coefficient alpha_L (K^-1) measured "
        "by TMA/dilatometry along a declared axis and temperature interval (distinguish "
        "differential vs. secant/interval-averaged CTE)."
    ),
)

LAMINA_THERMAL_STRESS = ObservableSpace(
    name="LaminaThermalStress",
    fields=(Field("sigma_22_lam", ENERGY_PER_LENGTH_CUBED),),
    tier="Composites",
    description=(
        "Local tensile-positive transverse ply thermal stress sigma_22 (Pa) "
        "from 6-DOF reversible Classical Laminate Theory at declared ply, face "
        "coordinate z, temperature, stress-free temperature, and restraint state."
    ),
)

FLEXURAL_MODULUS = ObservableSpace(
    name="FlexuralModulus",
    fields=(Field("E_flex", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    description=(
        "Chord or tangent flexural modulus (Pa) measured in three- or four-point "
        "bending per ASTM D7264 / ISO 14125 with declared span, thickness, and slope interval."
    ),
)

STORAGE_MODULUS_TENSILE = ObservableSpace(
    name="StorageModulus[dma_mode=tensile]",
    fields=(Field("E_prime_dma", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    labels={"dma_mode": "tensile"},
    description=(
        "Tensile dynamic storage modulus E' (Pa) measured by DMA at stated "
        "frequency, strain amplitude, temperature, axis, conditioning, and fixture."
    ),
)

LOSS_MODULUS_TENSILE = ObservableSpace(
    name="LossModulus[dma_mode=tensile]",
    fields=(Field("E_dprime_dma", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    labels={"dma_mode": "tensile"},
    description=(
        "Tensile dynamic loss modulus E'' (Pa) measured by DMA at stated "
        "frequency, strain amplitude, temperature, axis, conditioning, and fixture."
    ),
)

LOSS_FACTOR_TENSILE = ObservableSpace(
    name="LossFactor[dma_mode=tensile]",
    fields=(Field("tan_delta_tensile", DIMENSIONLESS),),
    tier="Mechanics",
    labels={"dma_mode": "tensile"},
    description=(
        "Tensile DMA loss tangent tan(delta) = E'' / E' (dimensionless) for paired "
        "tensile storage and loss moduli at identical frequency, amplitude, and temperature."
    ),
)

STORAGE_MODULUS_FLEXURAL = ObservableSpace(
    name="StorageModulus[dma_mode=flexural]",
    fields=(Field("E_prime_flex", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    labels={"dma_mode": "flexural"},
    description=(
        "Flexural dynamic storage modulus E'_flex (Pa) measured in bending DMA at "
        "stated frequency, strain amplitude, temperature, conditioning, and fixture."
    ),
)

LOSS_MODULUS_FLEXURAL = ObservableSpace(
    name="LossModulus[dma_mode=flexural]",
    fields=(Field("E_dprime_flex", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    labels={"dma_mode": "flexural"},
    description=(
        "Flexural dynamic loss modulus E''_flex (Pa) measured in bending DMA at "
        "stated frequency, strain amplitude, temperature, conditioning, and fixture."
    ),
)

LOSS_FACTOR_FLEXURAL = ObservableSpace(
    name="LossFactor[dma_mode=flexural]",
    fields=(Field("tan_delta_flexural", DIMENSIONLESS),),
    tier="Mechanics",
    labels={"dma_mode": "flexural"},
    description=(
        "Flexural DMA loss tangent tan(delta) = E''_flex / E'_flex (dimensionless) "
        "for paired flexural storage and loss moduli at identical test conditions."
    ),
)

STORAGE_MODULUS_SHEAR = ObservableSpace(
    name="StorageModulus[dma_mode=shear]",
    fields=(Field("G_prime_dma", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    labels={"dma_mode": "shear"},
    description=(
        "Shear dynamic storage modulus G' (Pa) measured by oscillatory rheometry "
        "or shear DMA at stated frequency, strain amplitude, temperature, and fixture."
    ),
)

LOSS_MODULUS_SHEAR = ObservableSpace(
    name="LossModulus[dma_mode=shear]",
    fields=(Field("G_dprime_dma", ENERGY_PER_LENGTH_CUBED),),
    tier="Mechanics",
    labels={"dma_mode": "shear"},
    description=(
        "Shear dynamic loss modulus G'' (Pa) measured by oscillatory rheometry "
        "or shear DMA at stated frequency, strain amplitude, temperature, and fixture."
    ),
)

LOSS_FACTOR_SHEAR = ObservableSpace(
    name="LossFactor[dma_mode=shear]",
    fields=(Field("tan_delta_shear", DIMENSIONLESS),),
    tier="Mechanics",
    labels={"dma_mode": "shear"},
    description=(
        "Shear DMA / oscillatory rheometer loss tangent tan(delta) = G'' / G' "
        "(dimensionless) for paired shear storage and loss moduli at identical conditions."
    ),
)

THERMAL_DIFFUSIVITY = ObservableSpace(
    name="ThermalDiffusivity",
    fields=(Field("a_th", DIFFUSIVITY),),
    tier="Composites",
    description=(
        "Macroscopic directional thermal diffusivity a_th (m^2/s) measured by "
        "laser flash analysis (ASTM E1461). Distinct from Einstein mass self-diffusion "
        "(Diffusivity) and phonon ModalDiffusivity."
    ),
)

NODES: tuple[Space, ...] = (
    CURE_RATE,
    SPECIFIC_CURE_ENTHALPY,
    DYNAMIC_VISCOSITY_NODE,
    COMPLEX_VISCOSITY_MAGNITUDE,
    GELATION_TIME,
    PROCESS_OUTLIFE,
    LINEAR_THERMAL_EXPANSION,
    LAMINA_THERMAL_STRESS,
    FLEXURAL_MODULUS,
    STORAGE_MODULUS_TENSILE,
    LOSS_MODULUS_TENSILE,
    LOSS_FACTOR_TENSILE,
    STORAGE_MODULUS_FLEXURAL,
    LOSS_MODULUS_FLEXURAL,
    LOSS_FACTOR_FLEXURAL,
    STORAGE_MODULUS_SHEAR,
    LOSS_MODULUS_SHEAR,
    LOSS_FACTOR_SHEAR,
    THERMAL_DIFFUSIVITY,
    SPECIFIC_HEAT_CAPACITY_CONSTANT_P,
)
