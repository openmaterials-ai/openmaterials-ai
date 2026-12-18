r"""Operator nodes of the electronic-transport domain.

Carrier transport from ab-initio scattering (the amset scan, AtomisticSkills
arXiv 2605.24002): the electronic-transport tensors amset computes from an
interpolated dense band structure plus momentum-relaxation-time scattering
(ADP + IMP + PIE + POP), the electronic-carrier partner of the phonon
(lattice) transport already on the map.

Node table:

  Node                                  quantity tag                     dimension                indices
  ------------------------------------  -------------------------------  -----------------------  ---------------
  StaticDielectricTensor                static_dielectric_tensor         DIMENSIONLESS            (alpha, beta)
  ElectronicDOS                         electronic_dos                   INVERSE_ENERGY           (E_dos,)
  ElectricalConductivity[carrier=       electrical_conductivity          ELECTRICAL_CONDUCTIVITY  ()
    electronic]
  SeebeckCoefficient                    seebeck_coefficient              SEEBECK                  ()
  ElectronicThermalConductivity         electronic_thermal_conductivity  THERMAL_CONDUCTIVITY     ()
  CarrierMobility                       carrier_mobility                 MOBILITY                 ()
  BallisticConductance                  ballistic_conductance            CONDUCTANCE              ()
  JunctionCurrent                       junction_current                 CURRENT                  ()

The carrier family (load-bearing). The electronic electrical conductivity has
the EXACT ELECTRICAL_CONDUCTIVITY exponent vector (M=-1,L=-3,T=3,I=2) = S/m of
the config-thermo ElectricalConductivity[carrier=ionic]: same physical
quantity (electrical conductivity), same dimension, differing only in which
particle carries the charge (band electrons/holes vs mobile ions). It joins the
one electrical_conductivity family through the registered carrier LABEL_KEY:
ElectricalConductivity[carrier=electronic] and [carrier=ionic] share the tag and
the dimension and stay distinct nodes (distinct uids) only by the carrier label,
mirroring the ThermalConductivity[transport_model=...] family pattern. The
carrier label and the ELECTRICAL_CONDUCTIVITY dimension are already live (the
config-thermo landing registered them); this node reuses them, mints nothing.

The lattice-vs-electronic kappa firewall (MANDATORY). ElectronicThermalConductivity
REUSES the THERMAL_CONDUCTIVITY dimension W/(m K) (M=1,L=1,T=-3,Th=-1) shared with
the map's nine lattice ThermalConductivity[*] nodes. They are the two ADDITIVE
contributions to the total measured thermal conductivity
(kappa_total = kappa_lattice + kappa_electronic), from different carriers,
operators, and domains. Merging them, or letting them false-merge on the shared
dimension, is a physics error, so this node carries its OWN quantity tag
electronic_thermal_conductivity (not the lattice thermal_conductivity tag and
not a carrier label on it): the own tag gives it a distinct uid at the identity
level, the firewall the amset scan mandates. amset's own source leaves the unit
open (data.py:483 '# TODO: confirm unit of kappa', and it serializes the
header unit as '?'). BoltzTraP2's calc_Onsager_coefficients settles it: kappa is in
W/(m K) whenever sigma is in S/m (bandlib.py:516-528 at 25.3.1).

StaticDielectricTensor is a THIRD distinct dielectric quantity: the static
(zero-frequency) eps_0 = eps_inf + the ionic (lattice-polarization)
contribution, which amset needs for the POP / PIE / IMP screening alongside the
high-frequency eps_inf. It is EMPHATICALLY distinct from the mapped electronic
DielectricTensor (eps_inf at infinite frequency): same DIMENSIONLESS rank-2
(alpha, beta) shape, different physics (ion-clamped high-frequency response vs
the fully relaxed static response), kept apart by the static_dielectric_tensor
quantity tag. It sits in the Sources tier alongside DielectricTensor (the
dielectric family), not in the Electronic-transport tier, though it is produced
by compute_static_dielectric here.

Serving shape. amset's transport tensors are full (n_doping, n_temperature, 3, 3)
arrays (the JSON output, data.py:412-420). The three transport nodes are served
here as SCALARS (sigma, S, kappa_e), matching the config-thermo sibling's scalar
shape for family consistency, with the (doping, T, 3, 3) tensor reality a
representation-layer packing. The scalars are the mean_window triple, the
Onsager triple of the direction-mean transport window: sigma = tr(sigma)/3,
S = tr(sigma S)/tr(sigma) and kappa_e = tr(K)/3 - T sigma S^2, with K the
zero-field tensor (omai/electronic_transport/mean_window.py). It equals trace/3
of each tensor only when S is isotropic. The single-number GaAs mobility is
amset's tensor_average, trace/3, at one (doping, T) point. For a mobility that
is the direction mean, since mu is linear in the transport weights at fixed n.
"""
from __future__ import annotations

from omai.operator.dimensions import (
    CONDUCTANCE,
    CURRENT,
    DIMENSIONLESS,
    ELECTRICAL_CONDUCTIVITY,
    INVERSE_ENERGY,
    MOBILITY,
    SEEBECK,
    THERMAL_CONDUCTIVITY,
)
from omai.operator.space import Field, ObservableSpace, Space

STATIC_DIELECTRIC_TENSOR = ObservableSpace(
    name="StaticDielectricTensor",
    fields=(Field("epsilon_0", DIMENSIONLESS, indices=("alpha", "beta")),),
    tier="Sources",
    description=(
        "Static (zero-frequency) macroscopic dielectric tensor eps_0 = "
        "eps_inf + the ionic (lattice-polarization) contribution: the "
        "ion-relaxed dielectric response, dimensionless rank-2 tensor over the "
        "Cartesian (alpha, beta) legs. amset needs BOTH the static eps_0 (this "
        "node) and the high-frequency electronic eps_inf (the mapped "
        "DielectricTensor) for the polar-optical-phonon, piezoelectric, and "
        "ionized-impurity scattering screening (inelastic.py:62-64). A THIRD "
        "distinct dielectric quantity: EMPHATICALLY NOT the electronic "
        "DielectricTensor eps_inf at infinite frequency (ion-clamped), from "
        "which it differs by the ionic contribution, and not the "
        "frequency-dependent eps(omega); kept apart by the "
        "static_dielectric_tensor quantity tag. Sits in the Sources tier with "
        "the dielectric family though computed by compute_static_dielectric "
        "(eps_inf + BornCharges over the phonon Frequency)."
    ),
)

ELECTRICAL_CONDUCTIVITY_ELECTRONIC = ObservableSpace(
    name="ElectricalConductivity[carrier=electronic]",
    fields=(Field("sigma", ELECTRICAL_CONDUCTIVITY, indices=()),),
    labels={"carrier": "electronic"},
    tier="Electronic transport",
    description=(
        "Electronic electrical conductivity sigma from Boltzmann transport "
        "over an interpolated band structure. amset gives the BoltzTraP2 "
        "Onsager conductivity with momentum-relaxation-time scattering "
        "(ADP + IMP + PIE + POP) replacing the constant relaxation time "
        "(transport.py:36-39). Wannier90 BoltzWann gives it on Wannier-"
        "interpolated bands with one constant relaxation time "
        "(boltzwann.F90:1495). BoltzTraP2 (btp2 integrate or btp2 dope) "
        "gives it on Fourier-interpolated bands with one uniform relaxation "
        "time or mean free path (interface.py:1572-1591), from the full sigma "
        "tensor of <base>.condtens (io.py:2060-2061). Dimension "
        "ELECTRICAL_CONDUCTIVITY "
        "(M=-1,L=-3,T=3,Theta=0,N=0,I=2,J=0), the S/m of siemens per metre, the "
        "EXACT exponent vector of the config-thermo ElectricalConductivity"
        "[carrier=ionic]: SAME quantity (electrical conductivity), SAME "
        "dimension, differing only in the charge carrier (band electrons/holes "
        "vs mobile ions). It joins the one electrical_conductivity family "
        "through the carrier=electronic label (a registered LABEL_KEY value): "
        "same tag and dimension as the ionic sibling, a distinct node only by "
        "the carrier label (the ThermalConductivity[transport_model=...] family "
        "pattern). amset serves it in S/m (data.py:484), NOT the ionic "
        "sibling's mS/cm (1 S/m = 10 mS/cm) nor S/cm (1 S/cm = 100 S/m): three "
        "serving units for one dimension. Served here as the scalar "
        "sigma = tr(sigma)/3, the sigma of the mean_window triple (the direction-"
        "mean transport window), with the (n_doping, n_temperature, 3, 3) tensor "
        "a representation-layer packing. amset, BoltzWann and BoltzTraP2 "
        "serve this triple. BoltzTraP2's .trace file (trace/3, io.py:2001-2004), "
        "a custom_tau run (io.py:2043-2046), a slab with vacuum, divided "
        "by a cell volume that includes the vacuum (interface.py:376), and a "
        "single spin channel of a --spin-resolved run (<base>.up.condtens or "
        "<base>.dn.condtens, interface.py:487-488) are refused. "
        "Positive doping is p-type, negative n-type."
    ),
)

SEEBECK_COEFFICIENT = ObservableSpace(
    name="SeebeckCoefficient",
    fields=(Field("S_seebeck", SEEBECK, indices=()),),
    tier="Electronic transport",
    description=(
        "Seebeck (thermopower) coefficient S from Boltzmann transport over an "
        "interpolated band structure: the BoltzTraP2 Onsager thermopower in "
        "amset (transport.py:36-39), the Wannier90 BoltzWann Seebeck tensor "
        "(boltzwann.F90:490-496), or the BoltzTraP2 S = pinv(L11) L12 of "
        "<base>.condtens (bandlib.py:830-831, io.py:2062). Dimension SEEBECK "
        "(M=1,L=2,T=-3,Theta=-1,N=0,I=-1,J=0) = V/K, built from the volt "
        "(VOLTAGE, the intercalation node's dimension) divided by a "
        "temperature. It is the first map dimension to carry BOTH the "
        "electric-current axis (I=-1) and the temperature axis (Theta=-1). "
        "amset serves it in microvolts per kelvin (the raw V/K multiplied by "
        "1e6, transport.py:191, and the source header unit is the micro-sign glyph "
        "muV/K, written ASCII in our notes), so the serving unit muv_per_k "
        "carries a 1e-6 factor to the canonical v_per_k. The SIGN carries the "
        "carrier type (positive for holes / p-type, negative for electrons / "
        "n-type). Served as the scalar S = tr(sigma S)/tr(sigma), the Seebeck "
        "coefficient of the direction-mean transport window (component "
        "mean_window). It equals tr(S)/3 when S or sigma is isotropic and in "
        "general differs from it when S is anisotropic. amset, BoltzWann and "
        "BoltzTraP2 serve this triple. BoltzTraP2's .trace file, which holds "
        "tr(S)/3 (io.py:2001-2004), a custom_tau run (io.py:2043-2046), a "
        "slab with vacuum (interface.py:376) and a single spin channel "
        "(interface.py:487-488) are refused. The "
        "(n_doping, n_temperature, 3, 3) tensor is a representation-layer "
        "packing. The power factor S^2 sigma and the figure of merit ZT are "
        "its downstream PowerFactor and ZT nodes."
    ),
)

ELECTRONIC_THERMAL_CONDUCTIVITY = ObservableSpace(
    name="ElectronicThermalConductivity",
    fields=(Field("kappa_e", THERMAL_CONDUCTIVITY, indices=()),),
    tier="Electronic transport",
    description=(
        "Electronic contribution kappa_e to the thermal conductivity from "
        "carrier transport, at zero electric current: the BoltzTraP2 Onsager "
        "electronic thermal conductivity in amset (transport.py:36-39, "
        "data.py:80), or K - T S^T sigma S from the Wannier90 BoltzWann "
        "tensors (boltzwann.md:45-71), or the BoltzTraP2 open-circuit kappa = "
        "L22 - T L11 S S of <base>.condtens (bandlib.py:807-838, "
        "io.py:2063-2064). REUSES the THERMAL_CONDUCTIVITY "
        "dimension W/(m K) (M=1,L=1,T=-3,Theta=-1) shared with the map's nine "
        "lattice ThermalConductivity[*] nodes, but is a DISTINCT quantity: the "
        "two are the ADDITIVE contributions to the total measured thermal "
        "conductivity (kappa_total = kappa_lattice + kappa_electronic), from "
        "different carriers, operators, and domains. It carries its OWN "
        "electronic_thermal_conductivity quantity tag (not the lattice "
        "thermal_conductivity tag, not a carrier label on it) so it gets a "
        "distinct uid: the MANDATORY firewall against a false-merge on the "
        "shared dimension. amset serializes the header unit as '?' "
        "(data.py:483-484). BoltzTraP2's calc_Onsager_coefficients puts kappa "
        "in W/(m K) whenever sigma is in S/m (bandlib.py:516-528). Served as "
        "the scalar kappa_e = tr(K)/3 - T sigma S^2, with K the zero-field "
        "tensor and sigma and S the mean_window values: the open-circuit "
        "conductivity of the direction-mean transport window (component "
        "mean_window). It equals tr(kappa_e)/3 only when S is isotropic. "
        "amset, BoltzWann and BoltzTraP2 serve this triple. BoltzTraP2's .trace "
        "file (trace/3, io.py:2001-2004), a custom_tau run (io.py:2043-2046), "
        "a slab with vacuum (interface.py:376) and a single spin channel "
        "(interface.py:487-488) are refused. The "
        "(n_doping, n_temperature, 3, 3) tensor is a representation-layer "
        "packing."
    ),
)

CARRIER_MOBILITY = ObservableSpace(
    name="CarrierMobility",
    fields=(Field("mu_carrier", MOBILITY, indices=()),),
    tier="Electronic transport",
    description=(
        "Charge-carrier mobility mu from ab-initio scattering transport: "
        "sigma / (n e) over the interpolated band structure with amset's "
        "per-mechanism scattering (transport.py:73-137). Dimension MOBILITY "
        "(M=-1,L=0,T=2,Theta=0,N=0,I=1,J=0) = m^2/(V s), derived L^2/(V s) = "
        "M^-1 T^2 I; the electric-current-axis I=+1 sign (as MagneticMoment "
        "carries), distinct exponents. amset serves it in cm^2/(V s) "
        "(transport.py:133-135), so the serving unit cm2_per_v_s carries a "
        "1e-4 factor to the canonical m2_per_v_s. COMPUTED FOR NON-METALS ONLY "
        "(transport.py:47-49; sigma / Seebeck / kappa_e are still computed for "
        "metals); with separate_mobility (default True) amset also reports a "
        "per-mechanism mobility breakdown (which channel limits mobility), a "
        "resolved-spectrum layer deferred here. Served as the scalar mu, amset's "
        "tensor_average, which is trace/3. mu is linear in the transport "
        "weights at fixed carrier density, so trace/3 is the direction mean "
        "(component mean_window). The GaAs single-number ~8500 electron / ~400 "
        "hole cm^2/Vs at 300 K is this value at one (doping, T). The "
        "(n_doping, n_temperature, 3, 3) tensor is a representation-layer "
        "packing."
    ),
)

ELECTRONIC_DOS = ObservableSpace(
    name="ElectronicDOS",
    fields=(Field("g_E", INVERSE_ENERGY, indices=("E_dos",)),),
    description=(
        "Electronic density of states g(E) = sum_nk delta(E - E_nk), the "
        "number of single-particle electronic states per unit energy at "
        "energy E. A 1-D array binned in electron energy E (a spectrum, the "
        "function-valuedness living in the spectrum layer, exactly as "
        "PhononDOS is one node binned in omega). EMPHATICALLY NOT the "
        "PhononDOS: that is the phonon g(omega) over vibrational frequencies "
        "(dimension inverse frequency, axis THz); this is the electronic "
        "g(E) over Kohn-Sham eigenvalues (dimension inverse ENERGY, axis eV). "
        "Same English word, different physics, different axis, different "
        "dimension: the two are kept apart structurally, not merely by name. "
        "Gauge-invariant (a spectral density over the band eigenvalues). The "
        "Fermi level and any band gap are readable off it but are separate "
        "quantities (BandGap is its own node)."
    ),
    tier="Electronic transport",
)

BALLISTIC_CONDUCTANCE = ObservableSpace(
    name="BallisticConductance",
    fields=(Field("G_bal", CONDUCTANCE, indices=()),),
    tier="Electronic transport",
    description=(
        "Zero-bias (equilibrium, zero-temperature Fermi-level) coherent "
        "Landauer-Buttiker ballistic electrical conductance per repeated "
        "transverse supercell: "
        "G_{bal} = (e^2 / h) * sum_{k_||} w_{k_||} Tr[t^dagger(k_||, E_F) t(k_||, E_F)], "
        "where t(k_||, E_F) is the transmission amplitude matrix at the Fermi "
        "level E_F summed over the full spin space and sum_{k_||} w_{k_||} = 1 "
        "over the 2D transverse Brillouin zone with transport axis orthogonal "
        "to the transverse cell vectors. Uses the spin-unambiguous trace "
        "convention with single-channel conductance quantum G_0 = e^2 / h "
        "(NOT 2 e^2 / h outside a spin-summed trace, which would double-count "
        "under spin-orbit coupling or collinear spin polarization): an ideal "
        "perfectly transmitting spin-degenerate mode contributes "
        "Tr[t^dagger t] = 2 (G = 2 e^2 / h), an ideal perfectly transmitting "
        "non-degenerate spinor channel contributes Tr[t^dagger t] = 1 "
        "(G = e^2 / h), and a general eigenchannel with transmission eigenvalue "
        "tau_n in [0, 1] contributes tau_n * e^2 / h. At finite temperature "
        "linear conductance involves the thermal derivative (-df/dE) of the "
        "Fermi-Dirac distribution rather than E_F alone. Dimension CONDUCTANCE "
        "(M^-1 L^-2 T^3 I^2, canonical unit siemens). Distinct from bulk "
        "per-length ElectricalConductivity[carrier=electronic] (S/m), from "
        "device-level ConductanceState, and from phonon "
        "ThermalConductance[transport_model=landauer] (W/K). Lead geometry, "
        "transverse supercell area, k_|| mesh, spin treatment, and "
        "scattering-region structure ride in instance conditions."
    ),
)

JUNCTION_CURRENT = ObservableSpace(
    name="JunctionCurrent",
    fields=(Field("I_junc", CURRENT, indices=()),),
    tier="Electronic transport",
    description=(
        "Steady-state finite-bias open-boundary NEGF Landauer-Buttiker "
        "electrical current across a two-terminal junction per repeated "
        "transverse supercell: "
        "I_{junc}(V_{bias}) = (e / h) * integral T(E, V_{bias}) "
        "[f_L(E) - f_R(E)] dE for energy E in joules, equivalently "
        "(e^2 / h) * integral T(E, V_{bias}) [f_L(E) - f_R(E)] dE_{eV} for "
        "energy in eV (e^2 / h = 3.8740458649318244e-5 S), where "
        "T(E, V_{bias}) = sum_{k_||} w_{k_||} Tr[Gamma_L G^r Gamma_R G^a] "
        "uses the spin-unambiguous full spin-space trace with "
        "sum_{k_||} w_{k_||} = 1 and f_{L,R}(E) are the Fermi-Dirac "
        "distributions of the left and right semi-infinite electrodes. "
        "Bias and orientation convention: with positive elementary charge "
        "e > 0, the chemical-potential bias is V_{bias} = (mu_L - mu_R) / e "
        "in volts (for an electrostatic potential shift of identical leads, "
        "Delta mu = -e (phi_L - phi_R)), and I_{junc} > 0 denotes net "
        "electron flow from left to right (L -> R, opposite in sign to "
        "conventional positive charge current L -> R), matching the SIESTA / "
        "TBtrans L -> R sign convention. Thermal contract: at equal electrode "
        "temperatures T_L = T_R = T (the isothermal contract of "
        "compute_junction_current), V_{bias} > 0 implies I_{junc} >= 0 for "
        "T(E, V) >= 0, I_{junc}(0) = 0, reservoir interchange "
        "(L <-> R, V_{bias} -> -V_{bias}) flips I_{junc} -> -I_{junc} "
        "(giving odd I(-V) = -I(V) only for inversion-symmetric junctions), "
        "and the zero-bias, zero-temperature linear-response slope is "
        "dI_{junc}/dV_{bias}|_{V_{bias}=0, T->0} = G_{bal} >= 0. Under "
        "unequal electrode temperatures (T_L != T_R, thermoelectric regime, "
        "outside the isothermal single-T edge), thermoelectric drive can "
        "reverse the sign of I_{junc} even at V_{bias} >= 0, and reservoir "
        "interchange must also swap T_L <-> T_R. Conservation: steady-state "
        "terminal current conservation requires independently evaluated "
        "terminal fluxes satisfying |I_L^(in) + I_R^(in)| / "
        "max(|I_L^(in)|, |I_R^(in)|, 1 pA) < 1e-3 (equivalently "
        "|I_{L->R} + I_{R->L}| / max(|I_{L->R}|, |I_{R->L}|, 1 pA) < 1e-3 "
        "for opposed directed fluxes, or reorienting the second flux as "
        "-I_{R->L} before taking the difference; a copied reciprocal value "
        "cannot independently verify conservation). Dimension CURRENT (I^1, "
        "canonical unit ampere). Bias voltage V_{bias}, electrode chemical "
        "potentials and temperatures, transverse k-mesh, contour quadrature, "
        "leads, basis, and spin treatment ride in instance conditions."
    ),
)

NODES: tuple[Space, ...] = (
    STATIC_DIELECTRIC_TENSOR,
    ELECTRONIC_DOS,
    ELECTRICAL_CONDUCTIVITY_ELECTRONIC,
    SEEBECK_COEFFICIENT,
    ELECTRONIC_THERMAL_CONDUCTIVITY,
    CARRIER_MOBILITY,
    BALLISTIC_CONDUCTANCE,
    JUNCTION_CURRENT,
)
