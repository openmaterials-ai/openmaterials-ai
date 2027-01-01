"""Physical dimensions for the operator layer.

The operator layer is unit-free (Principle 2): observables and
parameters carry a *dimension* but no unit choice. Units appear only on
representations, declared by adapters.

A Dimension is no longer a flat name-tag: it carries an exponent vector
over the seven SI base dimensions (M, L, T, Theta, N, I, J), with an
opaque escape hatch (exponents = None) for deliberately unmodeled
internals (Potential, Structure, Trajectory fields, the ACF kinds typed
OPAQUE). Multiplication, division, and integer powers compose the
exponents; equality and hash go by exponents (opaque dimensions compare
by name). Every existing named constant keeps its exact name and its call
sites, so serialized data that writes `dimension.name` is unaffected.

The `canonical()` string is the deterministic base-ordered rendering of
the exponents; it becomes part of node identity in kernel P2, so its form
must stay stable (fixed base order, fixed-length integer exponents).
"""

from __future__ import annotations

from dataclasses import dataclass


_BASE = ("M", "L", "T", "Th", "N", "I", "J")


def _synth_name(exps: tuple[int, ...]) -> str:
    """Name for a dimension synthesized by algebra.

    Synthesized (transient) dimensions are anonymous results of mul / div /
    pow; naming them by their canonical string keeps them printable without
    minting a registry entry. The named constants below pass explicit names
    instead, so their `.name` is stable for serialization.
    """
    parts = [f"{b}^{e}" for b, e in zip(_BASE, exps) if e != 0]
    return " ".join(parts) if parts else "1"


@dataclass(frozen=True, eq=False)
class Dimension:
    name: str
    exponents: tuple[int, int, int, int, int, int, int] | None = None

    @property
    def is_opaque(self) -> bool:
        return self.exponents is None

    def __eq__(self, other):
        if not isinstance(other, Dimension):
            return NotImplemented
        if self.is_opaque or other.is_opaque:
            return self.is_opaque and other.is_opaque and self.name == other.name
        return self.exponents == other.exponents

    def __hash__(self):
        return hash(self.exponents) if not self.is_opaque else hash(("opaque", self.name))

    def _require_algebra(self, other):
        if self.is_opaque or (isinstance(other, Dimension) and other.is_opaque):
            raise ValueError("no dimension algebra on opaque dimensions")

    def __mul__(self, other):
        self._require_algebra(other)
        exps = tuple(a + b for a, b in zip(self.exponents, other.exponents))
        return Dimension(_synth_name(exps), exps)

    def __truediv__(self, other):
        self._require_algebra(other)
        exps = tuple(a - b for a, b in zip(self.exponents, other.exponents))
        return Dimension(_synth_name(exps), exps)

    def __pow__(self, k: int):
        self._require_algebra(self)
        exps = tuple(a * k for a in self.exponents)
        return Dimension(_synth_name(exps), exps)

    def canonical(self) -> str:
        if self.is_opaque:
            return f"opaque:{self.name}"
        parts = [f"{b}^{e}" for b, e in zip(_BASE, self.exponents) if e != 0]
        return " ".join(parts) if parts else "1"


# Base dimensions.
MASS = Dimension("mass", (1, 0, 0, 0, 0, 0, 0))
TIME = Dimension("time", (0, 0, 1, 0, 0, 0, 0))

DIMENSIONLESS = Dimension("dimensionless", (0, 0, 0, 0, 0, 0, 0))
FREQUENCY = Dimension("frequency", (0, 0, -1, 0, 0, 0, 0))
# Frequency squared: the mass-weighted Hessian / dynamical-matrix eigenvalues
# are omega^2 (the dispersion equation reads D e = omega^2 e), so the
# DynamicalMatrix field carries this dimension, not FREQUENCY.
FREQUENCY_SQUARED = Dimension("frequency_squared", (0, 0, -2, 0, 0, 0, 0))
ENERGY = Dimension("energy", (1, 2, -2, 0, 0, 0, 0))
LENGTH = Dimension("length", (0, 1, 0, 0, 0, 0, 0))
TEMPERATURE = Dimension("temperature", (0, 0, 0, 1, 0, 0, 0))
ENERGY_PER_TEMPERATURE = Dimension("energy_per_temperature", (1, 2, -2, -1, 0, 0, 0))
ENERGY_PER_TEMPERATURE_PER_VOLUME = Dimension(
    "energy_per_temperature_per_volume", (1, -1, -2, -1, 0, 0, 0)
)
ENERGY_PER_TEMPERATURE_PER_MOLE = Dimension(
    "energy_per_temperature_per_mole", (1, 2, -2, -1, -1, 0, 0)
)
ENERGY_PER_MOLE = Dimension("energy_per_mole", (1, 2, -2, 0, -1, 0, 0))
LENGTH_TIMES_FREQUENCY = Dimension("length_times_frequency", (0, 1, -1, 0, 0, 0, 0))
ENERGY_PER_LENGTH_SQUARED = Dimension("energy_per_length_squared", (1, 0, -2, 0, 0, 0, 0))
ENERGY_PER_LENGTH_CUBED = Dimension("energy_per_length_cubed", (1, -1, -2, 0, 0, 0, 0))
# Force: M L T^-2. F = -dE/dx is an energy per unit length (ENERGY / LENGTH).
# Genuinely new; the ground-state Forces node carries it. Stress needs no new
# Dimension: a pressure M L^-1 T^-2 has the exact exponents of
# ENERGY_PER_LENGTH_CUBED (energy density), which Stress reuses.
FORCE = Dimension("force", (1, 1, -2, 0, 0, 0, 0))
THERMAL_CONDUCTIVITY = Dimension("thermal_conductivity", (1, 1, -3, -1, 0, 0, 0))
# Thermal conductance: power per temperature, W/K, the Landauer G(T) of a
# lead/junction system (a conductance, not the per-length conductivity above).
THERMAL_CONDUCTANCE = Dimension("thermal_conductance", (1, 2, -3, -1, 0, 0, 0))
# MD-primitive dimensions (phase 2 P2). length_per_time and
# length_times_frequency are both velocity, so they share exponents and
# compare equal by design.
LENGTH_PER_TIME = Dimension("length_per_time", (0, 1, -1, 0, 0, 0, 0))
LENGTH_SQUARED = Dimension("length_squared", (0, 2, 0, 0, 0, 0, 0))  # MeanSquaredDisplacement
INVERSE_ENERGY = Dimension("inverse_energy", (-1, -2, 2, 0, 0, 0, 0))  # ElectronicDOS g(E), states per energy
INVERSE_FREQUENCY = Dimension("inverse_frequency", (0, 0, 1, 0, 0, 0, 0))  # PhononDOS g(omega) and P3, delta sums over frequency
# The extensive heat current carries energy × velocity, M L^3 T^-3, in W m
# (= J m / s). It is the current LAMMPS compute heat/flux writes, with no 1/V.
# Dividing by the volume of the atoms it sums gives the heat flux in W/m^2.
ENERGY_TIMES_LENGTH_PER_TIME = Dimension(
    "energy_times_length_per_time", (1, 3, -3, 0, 0, 0, 0)
)
OPAQUE = Dimension("opaque")  # for parameter states like Potential whose internal structure is unmodeled
VOLUME = Dimension("volume", (0, 3, 0, 0, 0, 0, 0))
DIFFUSIVITY = Dimension("diffusivity", (0, 2, -1, 0, 0, 0, 0))  # length^2 / time
# Voltage: energy per charge, M L^2 T^-3 I^-1 (the volt). The map's first use
# of the electric-current base axis; the intercalation Voltage node carries it.
VOLTAGE = Dimension("voltage", (1, 2, -3, 0, 0, -1, 0))
# Magnetic (dipole) moment: current x area, L^2 I (the A m^2 of the Bohr
# magneton). Second current-axis dimension; the per-site MagneticMoment
# carries it. The mu_B convention lives in the unit registry, not here.
MAGNETIC_MOMENT = Dimension("magnetic_moment", (0, 2, 0, 0, 0, 1, 0))
# Electrical (ionic) conductivity: siemens per metre, S/m =
# M^-1 L^-3 T^3 I^2. Derived two ways (both agree): from Nernst-Einstein,
# (n/V)[L^-3] x z^2 e^2[I^2 T^2] x D[L^2 T^-1] / (k_B T)[M L^2 T^-2]; and from
# S/m first principles, S = A/V = I^2 T/(M L^2 T^-2) so S/m = M^-1 L^-3 T^3 I^2.
# The first I=+2 dimension on the map (Voltage at I=-1 already opened the
# electric-current axis; MagneticMoment carries I=+1). EMPHATICALLY NOT
# ThermalConductivity (1,1,-3,-1,0,0,0): different L and T signs, an I axis
# instead of a Theta axis; they share only the English word "conductivity".
ELECTRICAL_CONDUCTIVITY = Dimension("electrical_conductivity", (-1, -3, 3, 0, 0, 2, 0))
# Electrical conductance: the siemens, S = A/V = M^-1 L^-2 T^3 I^2
# (-1,-2,3,0,0,2,0). The two-terminal device conductance G (the reciprocal of a
# resistance), NOT the per-length ELECTRICAL_CONDUCTIVITY S/m (-1,-3,3,0,0,2,0):
# they differ by exactly one length axis (G = sigma x A/L, a conductivity times a
# geometric length factor), the SAME conductance-vs-conductivity split the map
# already draws for heat (THERMAL_CONDUCTANCE W/K vs THERMAL_CONDUCTIVITY W/(m K)).
# The conductance a resistive-switching device programs and reads; the analog
# device-metrology ConductanceState node carries it. Canonical unit the siemens.
CONDUCTANCE = Dimension("conductance", (-1, -2, 3, 0, 0, 2, 0))
# Electric current: the SI base dimension I (0,0,0,0,0,1,0), the ampere.
# Distinct from CONDUCTANCE (-1,-2,3,0,0,2,0), VOLTAGE (1,2,-3,0,0,-1,0), and
# ELECTRIC_CHARGE (0,0,1,0,0,1,0), satisfying CURRENT = CONDUCTANCE * VOLTAGE =
# ELECTRIC_CHARGE / TIME. The electronic-transport JunctionCurrent node carries it.
CURRENT = Dimension("current", (0, 0, 0, 0, 0, 1, 0))
# Electric charge, the coulomb (current times time): the elementary charge q_e
# that turns k_B T into a thermal voltage in the thermionic-emission law.
ELECTRIC_CHARGE = Dimension("electric_charge", (0, 0, 1, 0, 0, 1, 0))
# Current per squared temperature, A K^-2: the thermionic prefactor A_c A* of a
# contact (area times effective Richardson constant).
CURRENT_PER_TEMPERATURE_SQUARED = Dimension("current_per_temperature_squared", (0, 0, 0, -2, 0, 1, 0))
# Seebeck (thermopower) coefficient: volts per kelvin, V/K =
# M L^2 T^-3 I^-1 Th^-1. Built from VOLTAGE (M L^2 T^-3 I^-1, the volt) by
# dividing a temperature (adding Th^-1): S = V/K. The first dimension to carry
# BOTH the electric-current axis (I=-1, inherited from the volt) AND the
# temperature axis (Th=-1); amset serves it in microvolts per kelvin (the raw
# V/K multiplied by 1e6, transport.py:191).
SEEBECK = Dimension("seebeck", (1, 2, -3, -1, 0, -1, 0))
# Carrier mobility: metre squared per volt-second, m^2/(V.s) = L^2/(V.s) =
# M^-1 T^2 I. Derived: V.s = (M L^2 T^-3 I^-1)(T) = M L^2 T^-2 I^-1, so
# mu = L^2 / (M L^2 T^-2 I^-1) = M^-1 T^2 I. amset serves it in cm^2/(V.s)
# (transport.py:133-135); cm^2 -> m^2 is x1e-4. Third electric-current-axis
# dimension (I=+1, the sign MagneticMoment also carries), distinct exponents.
MOBILITY = Dimension("mobility", (-1, 0, 2, 0, 0, 1, 0))
# Thermal expansivity: the volumetric thermal expansion coefficient
# alpha = (1/V)(dV/dT)_P, reciprocal kelvin, 1/K = Th^-1
# (0,0,0,-1,0,0,0). The map's first pure inverse-temperature dimension; the
# quasi-harmonic ThermalExpansion node carries it. phonopy / matcalc serve it
# in 1/K (QHACalc key thermal_expansion_coefficients, _qha.py:298), so the
# canonical unit per_kelvin carries to_operator 1.0.
THERMAL_EXPANSIVITY = Dimension("thermal_expansivity", (0, 0, 0, -1, 0, 0, 0))
# Mass density: mass per unit volume, kg/m^3 = M L^-3 (1,-3,0,0,0,0,0). The
# LAMMPS metal-unit MD thermo 'density' column; the mechanics MassDensity node
# carries it. Canonical unit g/cm^3 (the metal serving unit), so the SI
# kg/m^3 carries to_operator 1e-3 (1 kg/m^3 = 1e-3 g/cm^3).
MASS_DENSITY = Dimension("mass_density", (1, -3, 0, 0, 0, 0, 0))
# Molar volume: volume per mole, m^3/mol = L^3 N^-1 (0,3,0,0,-1,0,0). The MolarVolume
# node (V_m = N_A V_cell, per mole of PRIMITIVE CELLS, the phonon molar basis)
# carries it: exactly CellVolume's VOLUME (0,3,0,0,0,0,0) times Avogadro's N^-1.
# It is the one node that closes the molar Gruneisen and C_P - C_V identities the
# whole-map physics review (2026-07-10) found the map one node short of. Canonical
# unit m3_per_mol; cm3_per_mol carries 1e-6 (1 cm^3/mol = 1e-6 m^3/mol).
VOLUME_PER_MOLE = Dimension("volume_per_mole", (0, 3, 0, 0, -1, 0, 0))
# Number density: count per unit volume, 1/m^3 = L^-3 (0,-3,0,0,0,0,0). The
# CarrierDensity node (mobile-carrier number density n_c, the Nernst-Einstein
# input) carries it: a pure inverse-volume, the count being dimensionless. It is
# the L^-3 factor that closes the executable Nernst-Einstein conductivity
# sigma = n_c z^2 e^2 D / (k_B T) (physics review, second supersede 2026-07-10).
# Canonical unit per_m3; per_cm3 carries 1e6 (1 cm^-3 = 1e6 m^-3).
NUMBER_DENSITY = Dimension("number_density", (0, -3, 0, 0, 0, 0, 0))
# Thermoelectric power factor: W m^-1 K^-2 = M L T^-3 Th^-2 (1,1,-3,-2,0,0,0). The
# PowerFactor node (PF = sigma_e S^2, ELECTRICAL_CONDUCTIVITY times SEEBECK squared)
# carries it: (-1,-3,3,0,0,2,0) + 2*(1,2,-3,-1,0,-1,0) = (1,1,-3,-2,0,0,0). Canonical
# unit w_per_m_k2. A genuinely new derived dimension, the thermoelectric-slice
# first fruit of the whole-map physics review.
POWER_FACTOR = Dimension("power_factor", (1, 1, -3, -2, 0, 0, 0))
# Interface (Kapitza) conductance: power per unit area per kelvin, W/(m^2 K) =
# M T^-3 Th^-1 (1,0,-3,-1,0,0,0). The InterfaceConductance node (the Kapitza
# thermal boundary conductance G at a filler/matrix interface) carries it. It is
# THERMAL_CONDUCTANCE (W/K, 1,2,-3,-1,0,0,0) divided by an area (L^2), i.e. a
# conductance PER AREA, and equally THERMAL_CONDUCTIVITY (W/(m K)) divided by a
# length: the Kapitza radius km/G is exactly a length (the dimensional gate proves
# the composite EMT edges on this). Distinct exponent vector from both, kept apart
# by its own tuple. Canonical unit w_per_m2_k; the common MW/(m^2 K) is 1e6.
INTERFACE_CONDUCTANCE = Dimension("interface_conductance", (1, 0, -3, -1, 0, 0, 0))
# Length per mole: m/mol = L N^-1 (0,1,0,0,-1,0,0). The InfraredIntensity node
# carries it: the integrated molar absorption coefficient of one IR band, the
# molar absorptivity (m^2/mol) integrated over wavenumber (m^-1). Canonical unit
# m_per_mol. The quantum-chemistry convention km/mol carries 1e3.
LENGTH_PER_MOLE = Dimension("length_per_mole", (0, 1, 0, 0, -1, 0, 0))
# Power per volume: W/m^3 = M L^-1 T^-3 (1,-1,-3,0,0,0,0). The VolumetricHeatSource
# node carries it: the heat a region of a device generates per unit volume.
# Distinct from ENERGY_PER_LENGTH_CUBED (1,-1,-2), an energy density. Canonical
# unit W_per_m3.
POWER_DENSITY = Dimension("power_density", (1, -1, -3, 0, 0, 0, 0))
# Dynamic viscosity: Pa s = M L^-1 T^-1 (1,-1,-1,0,0,0,0), equal to stress times time.
DYNAMIC_VISCOSITY = Dimension("dynamic_viscosity", (1, -1, -1, 0, 0, 0, 0))
# Mass-specific energy (e.g. DSC cure enthalpy): J/kg = L^2 T^-2 (0,2,-2,0,0,0,0).
SPECIFIC_ENERGY = Dimension("specific_energy", (0, 2, -2, 0, 0, 0, 0))
# Mass-specific heat capacity: J/(kg K) = L^2 T^-2 Th^-1 (0,2,-2,-1,0,0,0).
SPECIFIC_HEAT_CAPACITY = Dimension("specific_heat_capacity", (0, 2, -2, -1, 0, 0, 0))


DIMENSIONS: dict[str, Dimension] = {
    d.name: d
    for d in [
        MASS,
        TIME,
        DIMENSIONLESS,
        FREQUENCY,
        FREQUENCY_SQUARED,
        ENERGY,
        LENGTH,
        TEMPERATURE,
        ENERGY_PER_TEMPERATURE,
        ENERGY_PER_TEMPERATURE_PER_VOLUME,
        ENERGY_PER_TEMPERATURE_PER_MOLE,
        ENERGY_PER_MOLE,
        LENGTH_TIMES_FREQUENCY,
        ENERGY_PER_LENGTH_SQUARED,
        ENERGY_PER_LENGTH_CUBED,
        FORCE,
        THERMAL_CONDUCTIVITY,
        THERMAL_CONDUCTANCE,
        LENGTH_PER_TIME,
        LENGTH_SQUARED,
        ENERGY_TIMES_LENGTH_PER_TIME,
        OPAQUE,
        VOLUME,
        DIFFUSIVITY,
        VOLTAGE,
        MAGNETIC_MOMENT,
        ELECTRICAL_CONDUCTIVITY,
        CONDUCTANCE,
        CURRENT,
        ELECTRIC_CHARGE,
        CURRENT_PER_TEMPERATURE_SQUARED,
        SEEBECK,
        MOBILITY,
        THERMAL_EXPANSIVITY,
        MASS_DENSITY,
        VOLUME_PER_MOLE,
        NUMBER_DENSITY,
        POWER_FACTOR,
        INTERFACE_CONDUCTANCE,
        LENGTH_PER_MOLE,
        POWER_DENSITY,
        DYNAMIC_VISCOSITY,
        SPECIFIC_ENERGY,
        SPECIFIC_HEAT_CAPACITY,
    ]
}
