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
        "SI J/(m^3*K)."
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
        "(lines 402-404, 483-487)."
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
        "(lines 491-502) write 13 fields, so columns are read by position."
    ),
)
