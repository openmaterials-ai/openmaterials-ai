r"""almaBTE (space-time phonon BTE solver) adapter specs.

Anchored in ``scans/almabte.json`` (primary source: official release tarball
``almabte-v1.3.2.tar.gz`` from ``https://almabte.bitbucket.io/downloads/almabte-v1.3.2.tar.gz``,
SHA-256 ``06b072a35725d63c87b8705dad3101328c8eb4ab026b0da83797bc251ae2034d``,
Apache-2.0 per ``LICENSE`` and ``NOTICE``). Reuses three existing
thermal-transport map nodes and adds no node or edge. Only bulk runs are served:

  operator Space                                  almaBTE kappa_Tsweep anchor                native -> served
  ----------------------------------------------  -----------------------------------------  --------------------
  VolumetricHeatCapacity                          Cbulk - 3 kB/(N_q V) (kappa_Tsweep.cpp:417)  J/(m^3*K) -> J_per_m3_per_K
  ThermalConductivity[bte_solver=rta]             kappaRTA_*[W/m-K] (kappa_Tsweep.cpp:453)   W/(m*K) -> W_per_m_per_K
  ThermalConductivity[bte_solver=direct_inverse]  kappaBTE_*[W/m-K] (kappa_Tsweep.cpp:457)   W/(m*K) -> W_per_m_per_K

Conventions pinned by this module:
  * CSV layout (src/kappa_Tsweep.cpp:400-417,482-506). RTA-only mode writes
    Temp, then kappaRTA xx, xy, xz, yy, yz, zz (lines 400-404, 482-487).
    Full-BTE mode interleaves the two tensors as Temp, RTA_xx, BTE_xx,
    RTA_xy, BTE_xy, ..., RTA_zz, BTE_zz (lines 405-412, 490-501).
    kappa_Tsweep.cpp line 412 writes 'kappaRTA_zz[W/m-K]kappaBTE_zz[W/m-K],'
    with no comma between the two zz labels and a trailing comma, so the
    header has 13 fields with both zz labels in field 12 and field 13 empty.
    The data rows have 13 numbers. With <outputHeatCapacity/> both gain a
    14th field, Cbulk (lines 416-417, 505-506). Columns are read by
    position, not by header name. Only the upper triangle is written. The
    lower triangle is filled by symmetry from it. The stream has the default
    precision, so every value carries six significant digits.
  * Full-BTE solver. <fullBTE iterative="true"/> solves the linearised BTE
    with Eigen BiCGSTAB from the RTA guess, and iterative="false" with a
    partial-pivot LU factorisation (src/beyondRTA.cpp:412-431). Both map to
    ThermalConductivity[bte_solver=direct_inverse], the direct or iterative
    LBTE node. When the relative residual exceeds 1e-3 the code prints
    'solution of linear system might be unstable' to stdout only and still
    writes the tensor (src/beyondRTA.cpp:435-439). The stdout log is kept
    with the value, and a run whose log has that line at any temperature is
    not served.
  * Projected output. With <transportAxis/> kappa_Tsweep writes the scalar
    u.kappa.u along the normalised axis u, not the tensor
    (src/kappa_Tsweep.cpp:390-399,468-481). It is not served.
  * Bulk only. kappa_Tsweep detects a superlattice from the HDF5 scattering
    subgroups, not from the XML (src/kappa_Tsweep.cpp:277-293), and then
    replaces the elastic rate by the superlattice barrier and disorder terms
    (lines 301-370, 431-433). The full BTE keeps the cell's isotope
    in-scattering terms, so diagonal and off-diagonal elastic terms then
    differ (src/beyondRTA.cpp:105-108,128-140). A run on an .h5 with any
    superlattice subgroup is not served.
  * Fixed scattering settings. Elastic scattering is natural-abundance
    isotope or alloy mass disorder, always on, from the built-in periodic
    table (include/structures.hpp:83-85, src/periodic_table.cpp:243-252).
    No boundary scattering enters kappa_Tsweep (src/kappa_Tsweep.cpp:428-451).
    The three-phonon processes use adaptive Gaussian broadening with
    scalebroad = 0.1, fixed in VCAbuilder (src/VCAbuilder.cpp:335,794,
    src/processes.cpp:83), and a cut at nsigma = 2.83 standard deviations
    (include/constants.hpp:56). ShengBTE's default scalebroad is 1.0.
  * Polar dispersion. VCAbuilder reads _metadata, which gives the 2nd-order
    supercell and aborts the build when missing (src/VCAbuilder.cpp:238-263),
    and BORN when present, which switches the grid to the polar dispersion
    with the non-analytic correction (src/VCAbuilder.cpp:265-277,316-324).
  * Heat capacity. alma::calc_cv (include/bulk_properties.hpp:32-48) sums
    the Bose-Einstein mode kernels over all N_q = gridA*gridB*gridC
    q-points, multiplies by kB and divides by N_q and by V_cell in nm^3, so
    J/(nm^3 K).
    kappa_Tsweep.cpp:506 multiplies by 1e27 to write Cbulk[J/m^3-K].
    enforce_asr sets the three Gamma acoustic frequencies to zero
    (include/qpoint_grid.hpp:70-72, src/VCAbuilder.cpp:331), and
    bose_einstein_kernel returns 1 for them (include/utilities.hpp:330-331),
    so each gets its classical kB. Cbulk therefore exceeds the harmonic
    heat capacity by 3 kB / (N_q V_cell) at every temperature, 75 J/(m^3 K)
    for Si on a 24^3 grid. The served value is Cbulk - 3 kB / (N_q V_cell),
    with V_cell in m^3. calc_kappa and the full BTE skip these modes
    (src/bulk_properties.cpp:36-37, src/beyondRTA.cpp:450-456).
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
    "gridB and gridC, the SHA-256 of the .h5 file, and for each compound the "
    "SHA-256 of its POSCAR, FORCE_CONSTANTS, FORCE_CONSTANTS_3RD and "
    "_metadata files and of BORN or the statement that no BORN was used "
    "(nonpolar). An alloy records each constituent's files and the mix "
    "fractions. The fixed settings are stated with the value: natural-"
    "abundance isotope scattering always on, no boundary scattering, and "
    "adaptive Gaussian broadening with scalebroad 0.1. For the full BTE the "
    "iterative flag and the kappa_Tsweep stdout log are kept, and the log "
    "must show no 'might be unstable' line at any temperature. Runs on an "
    ".h5 with superlattice subgroups are not served."
)


ALMABTE_VOLUMETRIC_HEAT_CAPACITY = SpaceRepresentationSpec(
    space=VOLUMETRIC_HEAT_CAPACITY,
    representation_name="almabte",
    observable_units={"C_V_vol": "J_per_m3_per_K"},
    code_api={
        "C_V_vol": "kappa_Tsweep CSV column Cbulk[J/m^3-K] (1e27 * alma::calc_cv, src/kappa_Tsweep.cpp:416-417,505-506) minus 3 kB / (N_q V_cell) for the three zero-frequency Gamma acoustic modes",
    },
    notes=(
        "Bulk volumetric lattice heat capacity C_V in J/(m^3*K) emitted by "
        "kappa_Tsweep when <outputHeatCapacity/> is enabled "
        "(src/kappa_Tsweep.cpp:157-158,416-417,505-506). alma::calc_cv "
        "returns J/(nm^3*K), and kappa_Tsweep multiplies it by 1e27 to write "
        "SI J/(m^3*K). calc_cv is a sum over all q-points that gives each "
        "zero-frequency Gamma acoustic mode its classical kB "
        "(include/bulk_properties.hpp:39-44, include/qpoint_grid.hpp:70-72, "
        "include/utilities.hpp:330-331). The served value subtracts that "
        "excess, 3 kB / (N_q V_cell) with N_q = gridA*gridB*gridC and V_cell "
        "in m^3, which is 75 J/(m^3*K) for Si on a 24^3 grid. The result is "
        "the harmonic constant-volume heat capacity over the nonzero modes. "
        + CONDITIONS
    ),
)


ALMABTE_THERMAL_CONDUCTIVITY_RTA = SpaceRepresentationSpec(
    space=THERMAL_CONDUCTIVITY_RTA,
    representation_name="almabte",
    observable_units={"kappa": "W_per_m_per_K"},
    code_api={
        "kappa": "kappa_Tsweep CSV kappaRTA_*[W/m-K] columns (alma::calc_kappa, src/kappa_Tsweep.cpp:453): positions 2-7 in RTA-only mode (lines 400-404, 482-487) or 2, 4, ..., 12 in full-BTE mode (lines 405-412, 490-501)",
    },
    notes=(
        "Lattice thermal conductivity tensor in W/(m*K) in the relaxation-time "
        "approximation computed by alma::calc_kappa (src/kappa_Tsweep.cpp:453). "
        "The CSV holds the upper triangle (xx, xy, xz, yy, yz, zz), and the "
        "lower triangle is filled by symmetry. In RTA-only mode the columns "
        "are consecutive (lines 400-404, 482-487). In full-BTE mode they "
        "alternate with the BTE columns (lines 405-412, 490-501). Values "
        "carry six significant digits. The rates are three-phonon plus "
        "natural-abundance isotope or alloy mass-disorder scattering "
        "(src/kappa_Tsweep.cpp:428-451). Projected <transportAxis/> output and "
        "superlattice runs are not served. " + CONDITIONS
    ),
)


ALMABTE_THERMAL_CONDUCTIVITY_DIRECT = SpaceRepresentationSpec(
    space=THERMAL_CONDUCTIVITY_DIRECT,
    representation_name="almabte",
    observable_units={"kappa": "W_per_m_per_K"},
    code_api={
        "kappa": "kappa_Tsweep CSV kappaBTE_*[W/m-K] columns at positions 3, 5, ..., 13 in full-BTE mode (alma::beyondRTA::calc_kappa, src/kappa_Tsweep.cpp:405-412,457,490-501)",
    },
    notes=(
        "Full linearized phonon BTE lattice thermal conductivity in W/(m*K) "
        "computed by alma::beyondRTA::calc_kappa (src/kappa_Tsweep.cpp:457). "
        "kappa_Tsweep.cpp line 412 prints "
        "'kappaRTA_zz[W/m-K]kappaBTE_zz[W/m-K],' with no comma between the "
        "two zz labels and with a trailing comma. The numeric rows "
        "(lines 490-501) write 13 fields, so columns are read by position. "
        "The CSV holds the upper triangle, and the lower triangle is filled "
        "by symmetry. Values carry six significant digits. "
        "iterative=\"true\" uses BiCGSTAB from the RTA guess and "
        "iterative=\"false\" a partial-pivot LU solve "
        "(src/beyondRTA.cpp:412-431). The residual warning 'solution of "
        "linear system might be unstable' goes to stdout only "
        "(src/beyondRTA.cpp:435-439), so the stdout log is kept, and a run "
        "whose log has that line is not served. Superlattice runs are not "
        "served, because their diagonal and off-diagonal elastic terms "
        "describe different scattering (src/beyondRTA.cpp:105-108,128-140). "
        "Projected <transportAxis/> output is not served. " + CONDITIONS
    ),
)
