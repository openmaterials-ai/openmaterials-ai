r"""almaBTE (space-time phonon BTE solver) adapter specs.

Anchored in ``scans/almabte.json`` (primary source: official release tarball
``almabte-v1.3.2.tar.gz`` from ``https://almabte.bitbucket.io/downloads/almabte-v1.3.2.tar.gz``,
SHA-256 ``06b072a35725d63c87b8705dad3101328c8eb4ab026b0da83797bc251ae2034d``,
Apache-2.0 per ``LICENSE`` and ``NOTICE``). Reuses three existing
thermal-transport map nodes with zero new nodes and zero map identity churn:

  operator Space                                  almaBTE kappa_Tsweep anchor                native -> served
  ----------------------------------------------  -----------------------------------------  --------------------
  VolumetricHeatCapacity                          Cbulk[J/m^3-K] (kappa_Tsweep.cpp:417,506)  J/(m^3*K) -> J_per_m3_per_K
  ThermalConductivity[bte_solver=rta]             kappaRTA_*[W/m-K] (kappa_Tsweep.cpp:402)   W/(m*K) -> W_per_m_per_K
  ThermalConductivity[bte_solver=direct_inverse]  kappaBTE_*[W/m-K] (kappa_Tsweep.cpp:407)   W/(m*K) -> W_per_m_per_K

Conventions pinned by this module:
  * CSV header in full-BTE tensor mode (src/kappa_Tsweep.cpp:407-412). With
    full BTE on and no projection, line 412 writes
    'kappaRTA_zz[W/m-K]kappaBTE_zz[W/m-K],' with no comma between the two zz
    labels and a trailing comma. The header still splits into 13 fields, but
    field 12 holds both zz labels and field 13 is empty. The data rows
    (lines 491-502) write 13 numbers. Columns are read by position, not by
    header name.
  * Heat capacity units. alma::calc_cv (include/bulk_properties.hpp:32-48)
    returns kB / V per mode sum with V in nm^3, so J/(nm^3 K).
    kappa_Tsweep.cpp:506 multiplies by 1e27 to write Cbulk[J/m^3-K].
  * Full-BTE solver. <fullBTE iterative="true"/> solves the linearised BTE
    with Eigen BiCGSTAB from the RTA guess, and iterative="false" with a
    partial-pivot LU factorisation (src/beyondRTA.cpp:412-431). Both map to
    ThermalConductivity[bte_solver=direct_inverse], the direct or iterative
    LBTE node. When the relative residual exceeds 1e-3 the code prints
    'solution of linear system might be unstable' and still writes the
    tensor (src/beyondRTA.cpp:435-439). Such a run is not served.
  * Projected output. With <transportAxis/> kappa_Tsweep writes the scalar
    u.kappa.u along the normalised axis u, not the tensor
    (src/kappa_Tsweep.cpp:390-399,468-481). The tensor nodes are not served
    from projected output.
  * Scattering. The rates are three-phonon plus temperature-independent
    elastic two-phonon scattering from the isotope or mass-disorder
    g-factors of the cell, or the superlattice barrier and disorder terms
    for a superlattice (src/kappa_Tsweep.cpp:428-451). No boundary
    scattering enters kappa_Tsweep. VCAbuilder fixes the adaptive Gaussian
    broadening scale of the three-phonon processes at 0.1
    (src/VCAbuilder.cpp:335,794, src/processes.cpp:83).
  * Heat capacity. alma::calc_cv sums the Bose-Einstein mode heat capacity
    over the q-grid (include/bulk_properties.hpp:32-48). It is the harmonic
    constant-volume value.
  * Bundled third-party code. The tarball's external/ holds Eigen (primarily
    MPL-2.0, with some BSD and LGPL-2.1 files per COPYING.README), base-n
    (MIT), randutils (MIT), spglib 1.9.4 (BSD-3-Clause) and gmock 1.7.0
    (BSD-3-Clause).
"""

from __future__ import annotations

from omai.representation.adapter import SpaceRepresentationSpec
from omai.thermal_transport.operator.nodes import (
    THERMAL_CONDUCTIVITY_DIRECT,
    THERMAL_CONDUCTIVITY_RTA,
    VOLUMETRIC_HEAT_CAPACITY,
)


# One condition set for all three nodes, so two different runs never group
# together in cross-code comparison.
CONDITIONS = (
    "Each served value records the temperature T (K), the q-grid gridA, "
    "gridB and gridC, the compound or alloy in the HDF5 file with the "
    "SHA-256 of its POSCAR, FORCE_CONSTANTS and FORCE_CONSTANTS_3RD inputs, "
    "the superlattice UID if any, and for the full BTE the iterative flag."
)


ALMABTE_VOLUMETRIC_HEAT_CAPACITY = SpaceRepresentationSpec(
    space=VOLUMETRIC_HEAT_CAPACITY,
    representation_name="almabte",
    observable_units={"C_V_vol": "J_per_m3_per_K"},
    code_api={
        "C_V_vol": "kappa_Tsweep CSV column Cbulk[J/m^3-K] (1e27 * alma::calc_cv, src/kappa_Tsweep.cpp:417,506)",
    },
    notes=(
        "Bulk volumetric lattice heat capacity C_V in J/(m^3*K) emitted by "
        "kappa_Tsweep when <outputHeatCapacity/> is enabled "
        "(src/kappa_Tsweep.cpp:157-158,416-417,505-506). alma::calc_cv "
        "returns J/(nm^3*K), and kappa_Tsweep multiplies it by 1e27 to write "
        "SI J/(m^3*K). It is the harmonic constant-volume heat capacity, "
        "a Bose-Einstein sum over the q-grid (include/bulk_properties.hpp:32-48). "
        + CONDITIONS
    ),
)


ALMABTE_THERMAL_CONDUCTIVITY_RTA = SpaceRepresentationSpec(
    space=THERMAL_CONDUCTIVITY_RTA,
    representation_name="almabte",
    observable_units={"kappa": "W_per_m_per_K"},
    code_api={
        "kappa": "kappa_Tsweep CSV kappaRTA_*[W/m-K] columns (alma::calc_kappa, src/kappa_Tsweep.cpp:391-412,453,483-501)",
    },
    notes=(
        "Lattice thermal conductivity tensor in W/(m*K) in the relaxation-time "
        "approximation computed by alma::calc_kappa (src/kappa_Tsweep.cpp:453). "
        "Upper-triangle tensor order in CSV is (xx, xy, xz, yy, yz, zz) "
        "(lines 402-404, 483-487). The rates are three-phonon plus elastic "
        "isotope or mass-disorder scattering, or the superlattice terms "
        "(src/kappa_Tsweep.cpp:428-451). Projected <transportAxis/> output "
        "is a scalar along one axis and is not served (lines 390-399, "
        "468-481). " + CONDITIONS
    ),
)


ALMABTE_THERMAL_CONDUCTIVITY_DIRECT = SpaceRepresentationSpec(
    space=THERMAL_CONDUCTIVITY_DIRECT,
    representation_name="almabte",
    observable_units={"kappa": "W_per_m_per_K"},
    code_api={
        "kappa": "kappa_Tsweep CSV kappaBTE_*[W/m-K] columns (alma::beyondRTA::calc_kappa, src/kappa_Tsweep.cpp:395-412,457,491-502)",
    },
    notes=(
        "Full linearized phonon BTE lattice thermal conductivity in W/(m*K) "
        "computed by alma::beyondRTA::calc_kappa (src/kappa_Tsweep.cpp:457). "
        "In unprojected full-BTE mode, line 412 prints "
        "'kappaRTA_zz[W/m-K]kappaBTE_zz[W/m-K],' with no comma between the "
        "two zz labels and with a trailing comma. The numeric rows "
        "(lines 491-502) write 13 fields, so columns are read by position. "
        "iterative=\"true\" uses BiCGSTAB from the RTA guess and "
        "iterative=\"false\" a partial-pivot LU solve "
        "(src/beyondRTA.cpp:412-431). A run that prints 'solution of linear "
        "system might be unstable' (relative residual above 1e-3, "
        "src/beyondRTA.cpp:435-439) is not served. Projected <transportAxis/> "
        "output is not served. " + CONDITIONS
    ),
)
