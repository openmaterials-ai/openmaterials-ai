"""Quantum ESPRESSO (pp.x + average.x) adapter spec for WorkFunction.

Surface work function Phi_W = V_vac - E_F from a converged slab SCF calculation
(pw.x) followed by post-processing of the bare ionic plus Hartree electrostatic
potential (pp.x with plot_num=11) and planar averaging along the slab normal
(average.x):

  operator Space  QE artifact                                           unit
  --------------  ----------------------------------------------------  ----
  WorkFunction    pp.x plot_num=11 + average.x planar V_vac minus E_F   ev

Conventions pinned down by this module:

  * Electrostatic potential choice: plot_num=11 extracts V_bare + V_H (the
    electrostatic potential without the exchange-correlation term, avoiding
    slow XC decay and low-density numerical noise in the vacuum region).
  * Unit conversion trap: pp.x and average.x write the planar-averaged
    potential in Rydberg (Ry), whereas pw.x prints the Fermi energy E_F in eV.
    Multiply V_vac[Ry] by 13.605693122994 eV/Ry before subtracting E_F[eV].
  * Vacuum plateau criterion: the planar average must exhibit a flat zero-field
    plateau in the vacuum region (|dV_planar/dz| < 1e-3 eV/A over a vacuum span
    of at least 4 A). Asymmetric slabs require dipole correction
    (tefield=.true., dipfield=.true., edir=3) or ESM boundary conditions so the
    left and right vacuum plateaus are flat and unambiguously identified.
"""

from __future__ import annotations

from omai.analog_device_metrology.operator.nodes import WORK_FUNCTION
from omai.representation.adapter import SpaceRepresentationSpec

QE_WORK_FUNCTION = SpaceRepresentationSpec(
    space=WORK_FUNCTION,
    representation_name="qe",
    observable_units={"Phi_W": "ev"},
    code_api={
        "Phi_W": (
            "pp.x (plot_num=11, V_bare + V_H in Ry) planar-averaged along the "
            "surface normal with average.x (idir=3) to V_vac * 13.605693122994 "
            "eV/Ry minus pw.x Fermi energy E_F (eV)"
        ),
    },
    notes=(
        "Surface work function Phi_W = V_vac - E_F in eV from a converged slab "
        "pw.x SCF run post-processed with pp.x (plot_num=11, bare ionic plus "
        "Hartree electrostatic potential V_bare + V_H, excluding XC) and "
        "average.x planar averaging along the surface normal (idir=3). pp.x and "
        "average.x output V_vac in Rydberg while pw.x prints E_F in eV, so "
        "V_vac must be multiplied by 13.605693122994 eV/Ry before subtracting "
        "E_F. Requires a verified flat vacuum plateau (|dV_planar/dz| < 1e-3 "
        "eV/A over >= 4 A of vacuum as an acceptance check); asymmetric slabs "
        "require dipole correction (tefield=.true., dipfield=.true., where "
        "pp.x plot_num=11 includes the sawtooth dipole potential term in "
        "punch_plot.f90) or ESM boundary conditions so the target surface "
        "facet's vacuum level is unambiguously identified and flat. "
        "Slab thickness, termination, vacuum thickness, dipole/ESM settings, "
        "XC functional, UPFs, cutoffs, k-mesh, and smearing ride in instance "
        "conditions."
    ),
)
