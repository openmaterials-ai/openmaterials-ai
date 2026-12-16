r"""Citation and license credits for every code representation on the openmaterials map.

Giuseppe's rule: every code we represent MUST be cited (a paper / DOI) and MUST
carry its license. A code representation that appears on the map without both is a bug, not a
gap: the enforcement test (tests/test_code_credits.py) fails when a discovered
representation_name has no CODE_CREDITS entry, when its citation or license is
empty, or when its license is "UNKNOWN" without an explicit ALLOWED_UNKNOWN
waiver. Future representations cannot land uncredited.

THE SOURCING BAR (how each field below was obtained):

  * License: read from the ACTUAL license text, not memory. Preference order:
    (1) the LICENSE / COPYING file in the vendored clone at the repo root
    (kaldo/, lammps/, q-e/, phonopy/, phono3py/, shengbte/, AtomisticSkills/);
    (2) the package METADATA in an installed distribution or a downloaded wheel
    / sdist (pip show, or the wheels under /tmp/*src unzipped during the scans);
    (3) the project's GitHub LICENSE fetched over the network. Each entry records
    the SPDX-style short name plus a `license_source` note saying WHERE it was
    read. Proprietary codes (ORCA, VASP) carry their real commercial / academic
    terms, not an open license.

  * Citation: the code's own "how to cite" / CITATION.cff / README citation
    section FIRST (kaldo, LAMMPS, phonopy, phono3py, AtomisticSkills were read
    this way); otherwise the canonical method paper every practitioner cites,
    verified against a fetch of the project's citation page. DOIs are recorded
    only when verified; an unverifiable reference keeps doi=None with a note.

  * The mat-* skill representations (mat-elasticity, mat-diffusion-analysis,
    mat-equation-of-state, mat-surface-adsorption) are AtomisticSkills skills:
    they cite the AtomisticSkills paper (arXiv:2605.24002) and carry its MIT
    license (AtomisticSkills/LICENSE). The underlying-code representations they drive
    (mace, matgl, fairchem, ...) cite THAT code's own method paper.

Schema per representation (keyed by representation_name):

    {
      "name": str,              # the code's display name, as its project writes it
      "citation": str,          # one-line human-readable reference
      "doi": str | None,        # verified DOI, else None with a note in citation
      "license": str,           # SPDX-style short name, or a proprietary term
      "license_source": str,    # where the license was read (file / metadata)
      "url": str | None,        # project home / repo
    }
"""

from __future__ import annotations

CODE_CREDITS: dict[str, dict] = {
    # --- thermal transport ---------------------------------------------------
    "kaldo": {
        "name": "kALDo",
        "citation": "G. Barbalinardo, Z. Chen, N. W. Lundgren, D. Donadio, "
        "Efficient anharmonic lattice dynamics calculations of thermal "
        "transport in crystalline and disordered solids, J. Appl. Phys. 128, "
        "135104 (2020)",
        "doi": "10.1063/5.0020443",
        "license": "BSD-3-Clause",
        "license_source": "kaldo/LICENSE (vendored clone)",
        "url": "https://github.com/nanotheorygroup/kaldo",
    },
    "shengbte": {
        "name": "ShengBTE",
        "citation": "W. Li, J. Carrete, N. A. Katcho, N. Mingo, ShengBTE: A "
        "solver of the Boltzmann transport equation for phonons, Comput. Phys. "
        "Commun. 185, 1747 (2014)",
        "doi": "10.1016/j.cpc.2014.02.015",
        "license": "GPL-3.0-or-later",
        "license_source": "shengbte/LICENSE (vendored clone, GPL v3); Src/main.f90 on "
        "master grants version 3 or any later version (read 2026-11-18)",
        "url": "https://bitbucket.org/sousaw/shengbte",
    },
    "almabte": {
        "name": "almaBTE",
        "citation": "J. Carrete, B. Vermeersch, A. Katre, A. van Roekeghem, "
        "T. Wang, G. K. H. Madsen, and N. Mingo, almaBTE: A solver of the "
        "space-time dependent Boltzmann transport equation for phonons in "
        "structured materials, Comput. Phys. Commun. 220, 351-362 (2017)",
        "doi": "10.1016/j.cpc.2017.06.023",
        "license": "Apache-2.0",
        "license_source": "official release almabte-v1.3.2.tar.gz "
        "(SHA-256 06b072a35725d63c87b8705dad3101328c8eb4ab026b0da83797bc251ae2034d): "
        "LICENSE (Apache License 2.0), NOTICE (Copyright 2015-2018 The ALMA "
        "Project Developers) and the Apache-2.0 header of each source file. "
        "Bundled external/ code: Eigen (primarily MPL-2.0, some BSD and "
        "LGPL-2.1 files per COPYING.README), base-n and randutils (MIT), "
        "spglib 1.9.4 and gmock 1.7.0 (BSD-3-Clause)",
        "url": "https://almabte.bitbucket.io",
    },
    "phonopy": {
        "name": "phonopy",
        "citation": "A. Togo, L. Chaput, T. Tadano, I. Tanaka, Implementation "
        "strategies in phonopy and phono3py, J. Phys. Condens. Matter 35, "
        "353001 (2023)",
        "doi": "10.1088/1361-648X/acd831",
        "license": "BSD-3-Clause",
        "license_source": "phonopy/LICENSE (vendored clone); "
        "citation from phonopy/doc/citation.md",
        "url": "https://phonopy.github.io/phonopy/",
    },
    "phono3py": {
        "name": "phono3py",
        "citation": "A. Togo, L. Chaput, I. Tanaka, Distributions of phonon "
        "lifetimes in Brillouin zones, Phys. Rev. B 91, 094306 (2015)",
        "doi": "10.1103/PhysRevB.91.094306",
        "license": "BSD-3-Clause",
        "license_source": "phono3py/LICENSE (vendored clone); "
        "citation from phono3py/doc/citation.md",
        "url": "https://phonopy.github.io/phono3py/",
    },
    "gpumd": {
        "name": "GPUMD",
        "citation": "Z. Fan, W. Chen, V. Vierimaa, A. Harju, Efficient molecular "
        "dynamics simulations with many-body potentials on graphics processing "
        "units, Comput. Phys. Commun. 218, 10 (2017)",
        "doi": "10.1016/j.cpc.2017.05.003",
        "license": "LGPL-3.0-or-later",
        "license_source": "GPUMD README.md and src/main_gpumd/main.cu at v5.9.1, "
        "read 2026-11-18: LGPL version 3 or any later version, relicensed from "
        "GPL-3.0-or-later in commit ebe1eeb083 (2026-10-05), first released in "
        "v5.9.1; v5.9 and earlier are GPL-3.0-or-later",
        "url": "https://github.com/brucefan1983/GPUMD",
    },
    "lammps": {
        "name": "LAMMPS",
        "citation": "A. P. Thompson, H. M. Aktulga, R. Berger, et al., LAMMPS - "
        "a flexible simulation tool for particle-based materials modeling at "
        "the atomic, meso, and continuum scales, Comput. Phys. Commun. 271, "
        "108171 (2022)",
        "doi": "10.1016/j.cpc.2021.108171",
        "license": "GPL-2.0-only",
        "license_source": "lammps/LICENSE (vendored clone, GPL v2, no later-version "
        "grant); README: GNU Public License (GPL) version 2; CITATION.cff: "
        "GPL-2.0-only; citation from lammps/CITATION.cff",
        "url": "https://www.lammps.org",
    },
    "i-pi": {
        "name": "i-PI",
        "citation": "Y. Litman, V. Kapil, Y. M. Y. Feldman, et al., i-PI 3.0: "
        "a flexible and efficient framework for advanced atomistic simulations, "
        "J. Chem. Phys. 161, 062504 (2024)",
        "doi": "10.1063/5.0215869",
        "license": "GPL-3.0-or-later OR MIT (user's choice, dual license)",
        "license_source": "i-pi repo licenses/LICENSE.md (WebFetch, verified "
        "2026-07-11): 'i-PI is free software distributed under both the GPL and "
        "MIT licenses' (user's choice); the GPL is version 3 "
        "(licenses/license_GPL.txt) and file headers grant version 3 or any later "
        "version (ipi/engine/motion/phonons.py on master, read 2026-11-18)",
        "url": "https://ipi-code.org",
    },
    "plumed": {
        "name": "PLUMED",
        "citation": "G. A. Tribello, M. Bonomi, D. Branduardi, C. Camilloni, "
        "G. Bussi, PLUMED 2: New feathers for an old bird, Comput. Phys. Commun. "
        "185, 604 (2014)",
        "doi": "10.1016/j.cpc.2013.09.018",
        "license": "LGPL-3.0-or-later",
        "license_source": "plumed2 repo COPYING.LESSER (GNU LGPL v3, 29 June "
        "2007; verified 2026-07-11 from the reviewed cookbook-audit table); "
        "src/core/PlumedMain.cpp on master grants version 3 or any later version "
        "(read 2026-11-18)",
        "url": "https://www.plumed.org",
    },
    # --- DFT ground state / periodic quantum chemistry -----------------------
    "qe": {
        "name": "Quantum ESPRESSO",
        "citation": "P. Giannozzi, S. Baroni, N. Bonini, et al., QUANTUM "
        "ESPRESSO: a modular and open-source software project for quantum "
        "simulations of materials, J. Phys. Condens. Matter 21, 395502 (2009)",
        "doi": "10.1088/0953-8984/21/39/395502",
        "license": "GPL-2.0-or-later",
        "license_source": "q-e/LICENSE (vendored clone, GPL v2); README.md at qe-7.5 "
        "grants version 2 or any later version (read 2026-11-18)",
        "url": "https://www.quantum-espresso.org",
    },
    "abinit": {
        "name": "ABINIT",
        "citation": "M. J. Verstraete et al., Abinit 2025: New capabilities "
        "for the predictive modeling of solids and nanomaterials, J. Chem. "
        "Phys. 163, 164126 (2025), doi:10.1063/5.0288278. Also: X. Gonze et "
        "al., Comput. Phys. Commun. 248, 107042 (2020), "
        "doi:10.1016/j.cpc.2019.107042; A. H. Romero et al., J. Chem. Phys. "
        "152, 124102 (2020), doi:10.1063/1.5144261",
        "doi": "10.1063/5.0288278",
        "license": "GPL-3.0-only (a small number of routines, e.g. NOMAD CoE "
        "low-scaling GW and RPA, Apache-2.0)",
        "license_source": "abinit/abinit tag 10.8.3 (commit "
        "edbeb6602f0856ff3d74d9b7c6cec29eb01fff99): COPYING lines 1-4 grant "
        "GNU General Public License Version 3 with a small number of routines "
        "(e.g. NOMAD CoE low-scaling GW and RPA) under Apache-2.0; "
        "CITATION.cff lists license GPL-3.0; README.md still carries a legacy "
        "GPL-2.0-or-later notice",
        "url": "https://www.abinit.org",
    },
    "qe-d3q": {
        "name": "D3Q",
        "citation": "L. Paulatto, F. Mauri, M. Lazzeri, Anharmonic properties "
        "from a generalized third-order ab initio approach: Theory and "
        "applications to graphite and graphene, Phys. Rev. B 87, 214303 "
        "(2013); exact BTE: G. Fugallo, M. Lazzeri, L. Paulatto, F. Mauri, "
        "Ab initio variational approach for evaluating lattice thermal "
        "conductivity, Phys. Rev. B 88, 045430 (2013), "
        "doi:10.1103/PhysRevB.88.045430",
        "doi": "10.1103/PhysRevB.87.214303",
        "license": "GPL-2.0-only (thermal2: CeCILL-2.1 OR GPL-2.0-or-later; some "
        "files GPL-3.0-only; bundled minpack: Minpack)",
        "license_source": "anharmonic/d3q tag q-e-7.5, read 2026-10-01: "
        "LICENSE ('This code is licenced under GPLv2, you wll find a copy in "
        "the Doc subdirectory. Some libraries are available under GPLv3. The "
        "thermal2 part is dual licenced under CeCILL v 2.1.'), License (GPLv2, "
        "'GPLv2 and following' where possible) and the file headers: thermal2 "
        "CeCILL v2.1 and GPLv2-and-following, thermal2/PROGRAM_q2r.f90 "
        "GPLv2-and-following only, thermal2/functions.f90 embedding a GPLv3 "
        "quicksort; minpack/lapackified/DISCLAIMER and thermal2/lmdif_p.f90 "
        "the Minpack licence (University of Chicago, 1999), read 2026-10-04; "
        "both DOIs verified against Crossref metadata on 2026-10-01",
        "url": "https://github.com/anharmonic/d3q",
    },
    "vasp": {
        "name": "VASP",
        "citation": "G. Kresse, J. Furthmuller, Efficient iterative schemes for "
        "ab initio total-energy calculations using a plane-wave basis set, "
        "Phys. Rev. B 54, 11169 (1996)",
        "doi": "10.1103/PhysRevB.54.11169",
        "license": "Proprietary (VASP commercial license, vasp.at)",
        "license_source": "proprietary code, not vendored; terms per vasp.at "
        "(no open-source license file exists)",
        "url": "https://www.vasp.at",
    },
    "cp2k": {
        "name": "CP2K",
        "citation": "T. D. Kuhne, M. Iannuzzi, M. Del Ben, et al., CP2K: An "
        "electronic structure and molecular dynamics software package - "
        "Quickstep: Efficient and accurate electronic structure calculations, "
        "J. Chem. Phys. 152, 194103 (2020)",
        "doi": "10.1063/5.0007045",
        "license": "GPL-2.0-or-later",
        "license_source": "cp2k/cp2k LICENSE (GNU GPL v2) and src/start/cp2k.F "
        "line 5 SPDX-License-Identifier: GPL-2.0-or-later (v2026.2 commit 67b5da876dd6)",
        "url": "https://www.cp2k.org",
    },
    "gpaw": {
        "name": "GPAW",
        "citation": "J. J. Mortensen, A. H. Larsen, M. Kuisma, et al., "
        "GPAW: An open Python package for electronic structure calculations, "
        "J. Chem. Phys. 160, 092503 (2024)",
        "doi": "10.1063/5.0182685",
        "license": "GPL-3.0-or-later",
        "license_source": "gitlab.com/gpaw/gpaw tag 26.11.0 (commit "
        "f32716db9aa83a2c433e150dfadf19a114a7a832, 2026-11-30, "
        "https://gitlab.com/gpaw/gpaw/-/commit/f32716db9aa83a2c433e150dfadf19a114a7a832): "
        "LICENSE lines 1-4 (GPL "
        "version 3 or later) and pyproject.toml line 10 (GPL-3.0-or-later)",
        "url": "https://gpaw.readthedocs.io",
    },
    "dftbplus": {
        "name": "DFTB+",
        "citation": "B. Hourahine, M. Berdakin, J. Bich, et al., Recent "
        "Developments in DFTB+, a Software Package for Efficient Atomistic "
        "Quantum Mechanical Simulations, J. Phys. Chem. A 129, 5373-5390 "
        "(2025). Earlier overview: B. Hourahine et al., J. Chem. Phys. 152, "
        "124101 (2020), doi:10.1063/1.5143190",
        "doi": "10.1021/acs.jpca.5c01146",
        "license": "LGPL-3.0-or-later",
        "license_source": "dftbplus/dftbplus release 26.1 (commit "
        "edc91a06bcd72eec31e0e4eefe375d02f7f0c546, 2026-11-20, "
        "https://github.com/dftbplus/dftbplus/commit/edc91a06bcd72eec31e0e4eefe375d02f7f0c546): "
        "LICENSE lines 4-7 (LGPL version 3 or any later version), CITATION.cff "
        "line 15 (license: LGPL-3.0-or-later), COPYING.LESSER, and README.rst "
        "lines 149-153",
        "url": "https://dftbplus.org",
    },
    "siesta": {
        "name": "SIESTA",
        # Soler 2002 is the paper siesta 5.4.2 adds to its citations at run
        # time (Src/siesta_init.F:272), so it is the primary doi.
        "citation": "J. M. Soler, E. Artacho, J. D. Gale, et al., The SIESTA "
        "method for ab initio order-N materials simulation, J. Phys.: Condens. "
        "Matter 14, 2745-2779 (2002). Recent developments: A. Garcia et al., "
        "J. Chem. Phys. 152, 204108 (2020), doi:10.1063/5.0005077",
        "doi": "10.1088/0953-8984/14/11/302",
        "license": "GPL-3.0-only",
        "license_source": "gitlab.com/siesta-project/siesta tag 5.4.2 (commit "
        "e486d12067b96ff688179f0496d0ec21b6fae0ab, 2025-12-16, "
        "https://gitlab.com/siesta-project/siesta/-/commit/e486d12067b96ff688179f0496d0ec21b6fae0ab): "
        "SIESTA 5.4.2: GPL-3.0-only (source headers refer to COPYING, the "
        "GNU GPL version 3). COPYING lines 1-2 hold the GPL version 3 text, and "
        "Src/siesta.F and Src/write_subs.F lines 3-5 point to it without an "
        "or-later clause. siesta adds the Soler 2002 citation at run time "
        "(Src/siesta_init.F:272). The GitLab project licence and the conda-forge "
        "recipe both give GPL-3.0-only. Bundled components keep their own "
        "terms per NOTICE.txt, among them ELPA routines, the fdf library, "
        "fdict (MPL-2.0), ncdf (LGPL-3.0) and the BSD-style Src/Libs and "
        "MatrixSwitch",
        "url": "https://siesta-project.org",
    },
    # --- machine-learned interatomic potentials (driven via AtomisticSkills) -
    "mace": {
        "name": "MACE",
        "citation": "I. Batatia, D. P. Kovacs, G. N. C. Simm, C. Ortner, "
        "G. Csanyi, MACE: Higher order equivariant message passing neural "
        "networks for fast and accurate force fields, NeurIPS 35 (2022), "
        "arXiv:2206.07697",
        "doi": "10.48550/arXiv.2206.07697",
        "license": "MIT",
        "license_source": "mace-torch wheel METADATA "
        "(/tmp/mlipsrc/mace_torch-0.3.16-py3-none-any.whl)",
        "url": "https://github.com/ACEsuit/mace",
    },
    "allegro": {
        "name": "Allegro",
        "citation": "A. Musaelian, S. Batzner, A. Johansson, L. Sun, C. J. Owen, "
        "M. Kornbluth, and B. Kozinsky, Learning local equivariant representations "
        "for large-scale atomistic dynamics, Nat. Commun. 14, 579 (2023). "
        "Framework paper: C. W. Tan et al., High-performance training and "
        "inference for deep equivariant interatomic potentials, Digital Discovery "
        "(2026), doi:10.1039/D5DD00423C",
        "doi": "10.1038/s41467-023-36329-y",
        "license": "MIT",
        "license_source": "mir-group/allegro LICENSE and README.md (v0.8.3 commit 8bd074c87645, MIT) "
        "and mir-group/nequip LICENSE and CITATION.cff (v0.19.2 commit 627ea6cea848, MIT)",
        "url": "https://github.com/mir-group/allegro",
    },
    "nequip": {
        "name": "NequIP",
        # The foundation-paper title is the arXiv v2 title (2026-09-19).
        # README.md:69-73 at v0.19.2 still gives the v1 title, "Fast and
        # Accurate Foundation Models for Equivariant Machine-Learned
        # Interatomic Potentials".
        "citation": "C. W. Tan, M. L. Descoteaux, M. Kotak, et al., "
        "High-performance training and inference for deep equivariant "
        "interatomic potentials, Digital Discovery 5, 1558-1567 (2026), "
        "doi:10.1039/D5DD00423C. Architecture paper: S. Batzner, A. Musaelian, "
        "L. Sun, M. Geiger, J. P. Mailoa, M. Kornbluth, N. Molinari, T. E. "
        "Smidt, and B. Kozinsky, Nat. Commun. 13, 2453 (2022), "
        "doi:10.1038/s41467-022-29939-5. nequip.net foundation potentials: "
        "S. R. Kavanagh, C. W. Tan, M. Wang, et al., Fast and Accurate "
        "Equivariant Foundation Models for Atomistic Simulation, "
        "arXiv:2607.28461 (2026), doi:10.48550/arXiv.2607.28461",
        "doi": "10.1039/D5DD00423C",
        "license": "MIT",
        "license_source": "mir-group/nequip tag v0.19.2 (commit "
        "627ea6cea84836117e20f15731ac841e176667c0, 2026-11-16, "
        "https://github.com/mir-group/nequip/commit/627ea6cea84836117e20f15731ac841e176667c0): "
        "LICENSE lines 1-22 (MIT), CITATION.cff line 4 (license MIT), and "
        "pyproject.toml line 11 (license file)",
        "url": "https://github.com/mir-group/nequip",
    },
    "matgl": {
        "name": "MatGL",
        "citation": "C. Chen, S. P. Ong, A universal graph deep learning "
        "interatomic potential for the periodic table (M3GNet), Nat. Comput. "
        "Sci. 2, 718 (2022)",
        "doi": "10.1038/s43588-022-00349-3",
        "license": "BSD-3-Clause",
        "license_source": "matgl wheel METADATA "
        "(/tmp/mlipsrc/matgl-4.0.3-py3-none-any.whl)",
        "url": "https://github.com/materialsvirtuallab/matgl",
    },
    "chgnet": {
        "name": "CHGNet",
        "citation": "B. Deng, P. Zhong, K. Jun, J. Riebesell, K. Han, "
        "C. J. Bartel, and G. Ceder, CHGNet as a pretrained universal neural "
        "network potential for charge-informed atomistic modelling, Nature "
        "Machine Intelligence 5, 1031-1041 (2023), "
        "doi:10.1038/s42256-023-00716-3",
        "doi": "10.1038/s42256-023-00716-3",
        "license": "BSD-3-Clause-LBNL",
        "license_source": "CederGroupHub/chgnet tag v0.4.2 (commit "
        "8d04abc467630b30cd8349c2fe12eeab10f62171, 2025-09-22, "
        "https://github.com/CederGroupHub/chgnet/commit/8d04abc467630b30cd8349c2fe12eeab10f62171). "
        "LICENSE lines 1-44 carry the University of California / Lawrence "
        "Berkeley National Laboratory Modified BSD 3-Clause text and "
        "pyproject.toml:8 states Modified BSD. In-repo checkpoints under "
        "chgnet/pretrained/ carry no per-file notice and ship under the "
        "repository LICENSE. README.md:237 binds users of the MPtrj dataset "
        "to the Materials Project terms of use. That line concerns the "
        "dataset and sets no terms for the weights. Citation verified "
        "against citation.cff and Crossref.",
        "url": "https://github.com/CederGroupHub/chgnet",
    },
    "deepmd-kit": {
        "name": "DeePMD-kit",
        "citation": "J. Zeng et al., DeePMD-kit v3: A Multiple-Backend "
        "Framework for Machine Learning Potentials, J. Chem. Theory Comput. "
        "21, 4375-4385 (2025). Earlier releases: J. Zeng et al., J. Chem. "
        "Phys. 159, 054801 (2023), doi:10.1063/5.0155600; H. Wang et al., "
        "Comput. Phys. Commun. 228, 178-184 (2018), "
        "doi:10.1016/j.cpc.2018.03.016. README.md:264-266 also asks runs to "
        "cite the method paper for the model used, listed in CITATIONS.bib, "
        "for example DPA-2: D. Zhang et al., npj Comput. Mater. 10, 293 "
        "(2024), doi:10.1038/s41524-024-01493-2",
        "doi": "10.1021/acs.jctc.5c00340",
        "license": "LGPL-3.0-or-later",
        "license_source": "deepmodeling/deepmd-kit tag v3.2.1 (commit "
        "0df487b8fe5be2328edb57756d0575df280e554b, 2026-12-09, "
        "https://github.com/deepmodeling/deepmd-kit/commit/0df487b8fe5be2328edb57756d0575df280e554b): "
        "LICENSE (GNU LGPL v3), "
        "pyproject.toml line 19 (LGPL-3.0-or-later), README.md lines 286-287, "
        "and SPDX-License-Identifier: LGPL-3.0-or-later in deepmd/calculator.py:1",
        "url": "https://github.com/deepmodeling/deepmd-kit",
    },
    "sevennet": {
        "name": "SevenNet",
        "citation": "Y. Park, J. Kim, S. Hwang, and S. Han, Scalable Parallel "
        "Algorithm for Graph Neural Network Interatomic Potentials in "
        "Molecular Dynamics Simulations, J. Chem. Theory Comput. 20, "
        "4857-4868 (2024). Multi-fidelity: J. Kim et al., J. Am. Chem. Soc. "
        "147, 1042-1054 (2025), doi:10.1021/jacs.4c14455. SevenNet-Omni: J. Kim "
        "et al., Optimizing Cross-Domain Transfer for Universal Machine "
        "Learning Interatomic Potentials, Nat. Commun. 17, 3432 (2026), "
        "doi:10.1038/s41467-026-70195-8",
        "doi": "10.1021/acs.jctc.4c00190",
        "license": "MIT",
        "license_source": "MDIL-SNU/SevenNet tag v0.13.0 (commit "
        "3a7552c28b95cacd63040122128671cdf8f1cda8, 2026-06-19, "
        "https://github.com/MDIL-SNU/SevenNet/commit/3a7552c28b95cacd63040122128671cdf8f1cda8): "
        "LICENSE lines 1-21 (MIT, Copyright 2024 Yutack Park), pyproject.toml "
        "line 13 (license file) and line 17 (MIT classifier)",
        "url": "https://github.com/MDIL-SNU/SevenNet",
    },
    "fairchem": {
        "name": "fairchem",
        "citation": "B. M. Wood, M. Dzamba, X. Fu, et al., UMA: A Family of "
        "Universal Models for Atoms (2025), arXiv:2506.23971",
        "doi": "10.48550/arXiv.2506.23971",
        "license": "MIT",
        "license_source": "fairchem-core wheel METADATA "
        "(/tmp/mlipsrc/fairchem_core-2.21.0-py3-none-any.whl)",
        "url": "https://github.com/facebookresearch/fairchem",
    },
    # --- electronic transport ------------------------------------------------
    "amset": {
        "name": "AMSET",
        "citation": "A. M. Ganose, J. Park, A. Faghaninia, R. Woods-Robinson, "
        "K. A. Persson, A. Jain, Efficient calculation of carrier scattering "
        "rates from first principles, Nat. Commun. 12, 2222 (2021)",
        "doi": "10.1038/s41467-021-22440-5",
        "license": "BSD-3-Clause",
        "license_source": "amset wheel METADATA "
        "(/tmp/amsetsrc/amset-0.5.1-py3-none-any.whl, 'modified BSD')",
        "url": "https://github.com/hackingmaterials/amset",
    },
    "wannier90": {
        "name": "Wannier90",
        "citation": "G. Pizzi, V. Vitale, R. Arita, et al., Wannier90 as a "
        "community code: new features and applications, J. Phys.: Condens. "
        "Matter 32, 165902 (2020). BoltzWann module: G. Pizzi, D. Volja, "
        "B. Kozinsky, M. Fornari, and N. Marzari, Comput. Phys. Commun. 185, "
        "422-429 (2014), doi:10.1016/j.cpc.2013.09.015",
        "doi": "10.1088/1361-648X/ab51ff",
        "license": "LGPL-2.1-or-later",
        "license_source": "wannier-developers/wannier90 tag v4.0.4 (commit "
        "3738c0cc953e177a495ea5001ff0f098097712fc): CITATION.cff line 16 "
        "(license: LGPL-2.1-or-later), LICENSE (GNU LGPL v2.1), README.md "
        "lines 46 and 107, and src/postw90/boltzwann.F90 lines 5-9 (version 2.1 or any later version)",
        "url": "https://www.wannier.org",
    },
    "boltztrap2": {
        "name": "BoltzTraP2",
        "citation": "G. K. H. Madsen, J. Carrete, and M. J. Verstraete, "
        "BoltzTraP2, a program for interpolating band structures and "
        "calculating semi-classical transport coefficients, Comput. Phys. "
        "Commun. 231, 140-145 (2018)",
        "doi": "10.1016/j.cpc.2018.05.010",
        "license": "GPL-3.0-or-later",
        "license_source": "gitlab.com/sousaw/BoltzTraP2 tag v26.11.5 (commit "
        "c3144856a136b707ec7e3949273ab2482af23b7f, 2026-11-30, "
        "https://gitlab.com/sousaw/BoltzTraP2/-/commit/c3144856a136b707ec7e3949273ab2482af23b7f): "
        "pyproject.toml line 17 (license = 'GPL-3.0-or-later'), LICENSE.txt "
        "(GNU GPL v3 text), and source headers such as BoltzTraP2/bandlib.py "
        "lines 15-18 (version 3 or any later version)",
        "url": "https://gitlab.com/sousaw/BoltzTraP2",
    },
    "transiesta": {
        "name": "TranSIESTA",
        "citation": "N. Papior, N. Lorente, T. Frederiksen, A. Garcia, and "
        "M. Brandbyge, Improvements on non-equilibrium and transport Green "
        "function techniques: The next-generation TranSIESTA, Comput. Phys. "
        "Commun. 212, 8-24 (2017)",
        "doi": "10.1016/j.cpc.2016.09.022",
        "license": "GPL-3.0-only",
        "license_source": "gitlab.com/siesta-project/siesta tag 5.4.2 (commit "
        "e486d12067b96ff688179f0496d0ec21b6fae0ab, 2025-12-16, "
        "https://gitlab.com/siesta-project/siesta/-/commit/e486d12067b96ff688179f0496d0ec21b6fae0ab): "
        "SIESTA 5.4.2 release and distribution metadata (GitLab project "
        "license, conda-forge/package metadata) explicitly declare "
        "GPL-3.0-only; COPYING lines 1-2 hold the GNU GPL version 3 text and "
        "source headers refer to COPYING without an or-later clause. "
        "TranSIESTA and TBtrans ship inside SIESTA 5.4.2 under GPL-3.0-only "
        "(bundled components keep their own terms per NOTICE.txt)",
        "url": "https://siesta-project.org",
    },
    # --- materials / structure & configuration -------------------------------
    "pymatgen": {
        "name": "pymatgen",
        "citation": "S. P. Ong, W. D. Richards, A. Jain, et al., Python "
        "Materials Genomics (pymatgen): A robust, open-source python library "
        "for materials analysis, Comput. Mater. Sci. 68, 314 (2013)",
        "doi": "10.1016/j.commatsci.2012.10.028",
        "license": "MIT",
        "license_source": "pymatgen pip metadata (pip show pymatgen, License: MIT)",
        "url": "https://pymatgen.org",
    },
    "mp-api": {
        "name": "Materials Project API",
        "citation": "A. Jain, S. P. Ong, G. Hautier, et al., Commentary: The "
        "Materials Project: A materials genome approach to accelerating "
        "materials innovation, APL Mater. 1, 011002 (2013)",
        "doi": "10.1063/1.4812323",
        "license": "modified BSD (BSD-3-Clause)",
        "license_source": "mp-api pip metadata (pip show mp-api, License: modified BSD)",
        "url": "https://github.com/materialsproject/api",
    },
    "smol": {
        "name": "smol",
        "citation": "L. Barroso-Luque, J. H. Yang, F. Xie, et al., smol: A Python "
        "package for cluster expansions and beyond, J. Open Source Softw. 7, "
        "4504 (2022)",
        "doi": "10.21105/joss.04504",
        "license": "BSD-3-Clause",
        "license_source": "smol sdist PKG-INFO / LICENSE "
        "(/tmp/cfgsrc/smol-0.5.7.tar.gz, BSD)",
        "url": "https://github.com/CederGroupHub/smol",
    },
    "eon": {
        "name": "eOn",
        "citation": "R. Goswami, S. Chill, R. Terrell, G. Henkelman, et al., "
        "TheochemUI/eOn (v3.7.1), Zenodo (2026), doi:10.5281/zenodo.18529495. "
        "Methods: R. Goswami, arXiv:2510.21368 (2025); for NEB, R. Goswami, "
        "M. Gunde and H. Jonsson, Front. Chem. 14, 1807063 (2026). "
        "Original code paper: S. T. Chill, M. Welborn, R. Terrell, L. Zhang, "
        "J.-C. Berthet, A. Pedersen, H. Jonsson, and G. Henkelman, "
        "Model. Simul. Mater. Sci. Eng. 22, 055002 (2014), "
        "doi:10.1088/0965-0393/22/5/055002",
        "doi": "10.5281/zenodo.18529495",
        "license": "BSD-3-Clause",
        "license_source": "TheochemUI/eOn LICENSE and CITATION.cff "
        "(v3.7.1 commit 74f19102dc21, BSD 3-Clause License)",
        "url": "https://github.com/TheochemUI/eOn",
    },
    "pymatgen-analysis-diffusion": {
        "name": "pymatgen-analysis-diffusion",
        "citation": "I.-H. Chu, Z. Deng, H. Nguyen, et al., pymatgen-analysis-"
        "diffusion (pymatgen-diffusion add-on); method: Z. Deng, Z. Zhu, "
        "I.-H. Chu, S. P. Ong, Data-Driven First-Principles Methods for the "
        "Study and Design of Alkali Superionic Conductors, Chem. Mater. 29, "
        "281 (2017)",
        "doi": "10.1021/acs.chemmater.6b02648",
        "license": "BSD-3-Clause",
        "license_source": "pymatgen-analysis-diffusion wheel METADATA "
        "(/tmp/cfgsrc/pymatgen_analysis_diffusion-2025.11.15-py3-none-any.whl)",
        "url": "https://github.com/materialsvirtuallab/pymatgen-analysis-diffusion",
    },
    "rxn-network": {
        "name": "reaction-network",
        "citation": "M. J. McDermott, S. S. Dwaraknath, K. A. Persson, A "
        "graph-based network for predicting chemical reaction pathways in "
        "solid-state materials synthesis, Nat. Commun. 12, 3097 (2021)",
        "doi": "10.1038/s41467-021-23339-x",
        "license": "modified BSD (BSD-3-Clause)",
        "license_source": "reaction-network wheel METADATA "
        "(/tmp/cfgsrc/reaction_network-8.3.0-py3-none-any.whl, 'modified BSD')",
        "url": "https://github.com/GENESIS-EFRC/reaction-network",
    },
    "diffcsp": {
        "name": "DiffCSP",
        "citation": "R. Jiao, W. Huang, P. Lin, J. Han, P. Chen, Y. Lu, Y. Liu, "
        "Crystal Structure Prediction by Joint Equivariant Diffusion (DiffCSP), "
        "NeurIPS 36 (2023), arXiv:2309.04475; space-group-constrained variant "
        "DiffCSP++ arXiv:2402.03992",
        "doi": "10.48550/arXiv.2309.04475",
        "license": "MIT",
        "license_source": "DiffCSP GitHub LICENSE (WebFetch)",
        "url": "https://github.com/jiaor17/DiffCSP",
    },
    "mattergen": {
        "name": "MatterGen",
        "citation": "C. Zeni, R. Pinsler, D. Zugner, et al., A generative model "
        "for inorganic materials design (MatterGen), Nature 639, 624 (2025)",
        "doi": "10.1038/s41586-025-08628-5",
        "license": "MIT",
        "license_source": "MatterGen GitHub LICENSE (WebFetch)",
        "url": "https://github.com/microsoft/mattergen",
    },
    "xtb": {
        "name": "xtb",
        "citation": "C. Bannwarth, E. Caldeweyher, S. Ehlert, et al., Extended "
        "tight-binding quantum chemistry methods, WIREs Comput. Mol. Sci. 11, "
        "e1493 (2020); method: C. Bannwarth, S. Ehlert, S. Grimme, GFN2-xTB, "
        "an Accurate and Broadly Parametrized Self-Consistent Tight-Binding "
        "Quantum Chemical Method with Multipole Electrostatics and "
        "Density-Dependent Dispersion Contributions, J. Chem. Theory Comput. "
        "15, 1652 (2019)",
        "doi": "10.1002/wcms.1493",
        "license": "LGPL-3.0-or-later",
        "license_source": "grimme-lab/xtb license (gh api repos/grimme-lab/xtb/"
        "license -> spdx_id LGPL-3.0, verified 2026-07-22; README.md on main grants "
        "version 3 or any later version, read 2026-11-18); software-paper DOI "
        "verified via doi.org metadata 2026-07-22 (Bannwarth 2020, WIREs "
        "Comput. Mol. Sci.)",
        "url": "https://github.com/grimme-lab/xtb",
    },
    # --- the package's own evaluators ---
    "openmaterials-ai": {
        "name": "openmaterials-ai",
        "citation": "Da Vinci Labs, openmaterials.ai: an open map of materials "
        "physics (CITATION.cff), the openmaterials-ai package (software)",
        "doi": "10.5281/zenodo.25167524",
        "license": "Apache-2.0 AND CC-BY-4.0",
        "license_source": "pyproject.toml license expression and the LICENSE, "
        "LICENSE-DATA and NOTICE files (code Apache-2.0, map data CC BY 4.0)",
        "url": "https://github.com/openmaterials-ai/openmaterials-ai",
    },
    # --- thermochemistry -----------------------------------------------------
    "pycalphad": {
        "name": "pycalphad",
        "citation": "R. Otis, Z.-K. Liu, pycalphad: CALPHAD-based Computational "
        "Thermodynamics in Python, J. Open Res. Softw. 5, 1 (2017)",
        "doi": "10.5334/jors.140",
        "license": "MIT",
        "license_source": "pycalphad wheel METADATA "
        "(/tmp/pcsrc/pycalphad-0.11.2-cp312-...-macosx.whl)",
        "url": "https://pycalphad.org",
    },
    # --- molecular -----------------------------------------------------------
    "openmm": {
        "name": "OpenMM",
        "citation": "P. Eastman, J. Swails, J. D. Chodera, et al., OpenMM 7: "
        "Rapid development of high performance algorithms for molecular "
        "dynamics, PLoS Comput. Biol. 13, e1005659 (2017)",
        "doi": "10.1371/journal.pcbi.1005659",
        "license": "MIT (with LGPL parts)",
        "license_source": "OpenMM GitHub README (WebFetch): most source is "
        "MIT or LGPL; not vendored here",
        "url": "https://openmm.org",
    },
    "orca": {
        "name": "ORCA",
        "citation": "F. Neese, Software update: The ORCA program system, "
        "Version 6.0, WIREs Comput. Mol. Sci. 15, e70019 (2025)",
        "doi": "10.1002/wcms.70019",
        "license": "Proprietary (ORCA: free for academic use; commercial "
        "license via FACCTs)",
        "license_source": "proprietary binary, not vendored; terms per "
        "orcaforum / FACCTs (no open-source license file exists)",
        "url": "https://www.faccts.de/orca/",
    },
    "pyscf": {
        "name": "PySCF",
        "citation": "Q. Sun, M. R. Hermes, X. Wu, et al., The Python simulations "
        "of chemistry framework: 10 years of an open-source quantum chemistry "
        "project, J. Chem. Phys. 165, 102502 (2026)",
        "doi": "10.1063/5.0337441",
        "license": "Apache-2.0",
        "license_source": "pyscf/pyscf LICENSE (commit dc78c7b13b43, read "
        "2026-12-09) and pyscf/gpu4pyscf LICENSE (commit 24902ae62e85, "
        "identical Apache-2.0 blob 261eeb9e)",
        "url": "https://pyscf.org",
    },
    "gromacs": {
        "name": "GROMACS",
        "citation": "M. Abraham, A. Alekseenko, et al., GROMACS 2026.4 source code, "
        "Zenodo (2026), doi:10.5281/zenodo.23102386. Research paper: "
        "M. J. Abraham, T. Murtola, R. Schulz, S. Pall, J. C. Smith, "
        "B. Hess, and E. Lindahl, GROMACS: High performance molecular simulations "
        "through multi-level parallelism from laptops to supercomputers, "
        "SoftwareX 1-2, 19-25 (2015), doi:10.1016/j.softx.2015.06.001",
        "doi": "10.5281/zenodo.23102386",
        "license": "LGPL-2.1-or-later",
        "license_source": "gromacs/gromacs CITATION.cff, COPYING, and src/programs/gmx.cpp "
        "header (v2026.4 commit 6c69f720aa73, LGPL version 2.1 or any later version)",
        "url": "https://www.gromacs.org",
    },
    "bamboo": {
        "name": "BAMBOO",
        "citation": "S. Gong, Y. Zhang, Z. Mu, Z. Pu, H. Wang, X. Han, Z. Yu, "
        "M. Chen, T. Zheng, Z. Wang, L. Chen, Z. Yang, X. Wu, S. Shi, W. Gao, "
        "W. Yan, and L. Xiang, A predictive machine learning force-field "
        "framework for liquid electrolyte development, Nature Machine "
        "Intelligence 7, 543-552 (2025), doi:10.1038/s42256-025-01009-7",
        "doi": "10.1038/s42256-025-01009-7",
        "license": "GPL-2.0-or-later",
        "license_source": "bytedance/bamboo models/bamboo_get.py:4-7 and "
        "pair/src/pair_bamboo.cpp:5-8 headers at master commit 386ac0f256eb "
        "(2026-03-24, GPL version 2 or any later version). LICENSE carries "
        "GPL v2, Notice.txt holds copyright, and README.md:320 states GPL v2 "
        "for the project (in-repo checkpoints carry no per-file notice). "
        "pair/init_compile.sh compiles pair_bamboo*.cpp into LAMMPS "
        "stable_2Aug2023_update3 (GPL-2.0-only), making the compiled lmp "
        "binary GPL-2.0-only.",
        "url": "https://github.com/bytedance/bamboo",
    },
    # --- AtomisticSkills skill representations (cite the AtomisticSkills paper) ---------
    "mat-elasticity": {
        "name": "AtomisticSkills mat-elasticity",
        "citation": "B. Deng, B. Li, M. Cox, et al., Harnessing AtomisticSkills "
        "for Agentic Atomistic Research (2026), arXiv:2605.24002 "
        "(mat-elasticity skill)",
        "doi": "10.48550/arXiv.2605.24002",
        "license": "MIT",
        "license_source": "AtomisticSkills/LICENSE (vendored clone, MIT); "
        "citation from AtomisticSkills/README.md",
        "url": "https://github.com/learningmatter-mit/AtomisticSkills",
    },
    "mat-diffusion-analysis": {
        "name": "AtomisticSkills mat-diffusion-analysis",
        "citation": "B. Deng, B. Li, M. Cox, et al., Harnessing AtomisticSkills "
        "for Agentic Atomistic Research (2026), arXiv:2605.24002 "
        "(mat-diffusion-analysis skill)",
        "doi": "10.48550/arXiv.2605.24002",
        "license": "MIT",
        "license_source": "AtomisticSkills/LICENSE (vendored clone, MIT); "
        "citation from AtomisticSkills/README.md",
        "url": "https://github.com/learningmatter-mit/AtomisticSkills",
    },
    "mat-equation-of-state": {
        "name": "AtomisticSkills mat-equation-of-state",
        "citation": "B. Deng, B. Li, M. Cox, et al., Harnessing AtomisticSkills "
        "for Agentic Atomistic Research (2026), arXiv:2605.24002 "
        "(mat-equation-of-state skill)",
        "doi": "10.48550/arXiv.2605.24002",
        "license": "MIT",
        "license_source": "AtomisticSkills/LICENSE (vendored clone, MIT); "
        "citation from AtomisticSkills/README.md",
        "url": "https://github.com/learningmatter-mit/AtomisticSkills",
    },
    "mat-surface-adsorption": {
        "name": "AtomisticSkills mat-surface-adsorption",
        "citation": "B. Deng, B. Li, M. Cox, et al., Harnessing AtomisticSkills "
        "for Agentic Atomistic Research (2026), arXiv:2605.24002 "
        "(mat-surface-adsorption skill)",
        "doi": "10.48550/arXiv.2605.24002",
        "license": "MIT",
        "license_source": "AtomisticSkills/LICENSE (vendored clone, MIT); "
        "citation from AtomisticSkills/README.md",
        "url": "https://github.com/learningmatter-mit/AtomisticSkills",
    },
    # --- circuit simulation --------------------------------------------------
    "ngspice": {
        "name": "ngspice",
        # The project states no citation request (web site, README, manual);
        # the user's manual of the registered release is the reference, as
        # its title page reads. No DOI exists (DataCite and Crossref searched
        # 2026-10-28).
        "citation": "H. Vogt, G. Atkinson, D. Warning, P. Nenzi, Ngspice "
        "User's Manual, Version 47 (ngspice release version), 11 August 2026, "
        "https://ngspice.sourceforge.io/docs.html",
        "doi": None,
        # The executable of a default build (configure defaults: XSPICE, OSDI
        # and KLU on; CIDER, tclspice and NDEV off), as COPYING assigns its parts.
        "license": "BSD-3-Clause AND LGPL-2.0-or-later AND LGPL-2.1-or-later "
        "AND MPL-2.0 AND GPL-2.0-or-later AND LicenseRef-ngspice-sparse",
        "license_source": "ngspice-47.tar.gz (sha256 894e6496...675f) and git tag "
        "ngspice-47 (a80f6e3e), COPYING read 2026-10-28: 'Modified BSD' for all "
        "source except: src/frontend/numparam LGPLv2 or newer (file headers: "
        "LGPL version 2 or later); src/maths/KLU LGPLv2 (COPYING appends the "
        "LGPL 2.1 text; colamd*.c state LGPL 2.1 or later, the klu*, btf* and "
        "amd* files carry no notice of their own, so LGPL-2.1-or-later for KLU "
        "is inferred from COPYING and the appended text); src/osdi MPLv2.0; "
        "src/xspice public domain except src/xspice/icm/table GPLv2 or newer "
        "(table.cm, loaded by the default spinit); src/maths/sparse an "
        "unnamed permissive notice (Kundert and the University of California: "
        "use, copy, modify and distribute with copyright notices retained and "
        "credit given), here LicenseRef-ngspice-sparse. Not in a default build: "
        "src/tclspice.c (LGPLv2), src/spicelib/devices/ndev (public domain). "
        "The manual is CC-BY-SA-4.0",
        "url": "https://ngspice.sourceforge.io",
    },
    # --- foundation library --------------------------------------------------
    "ase": {
        "name": "ASE",
        "citation": "A. Hjorth Larsen, J. J. Mortensen, J. Blomqvist, et al., The "
        "atomic simulation environment - a Python library for working with "
        "atoms, J. Phys. Condens. Matter 29, 273002 (2017)",
        "doi": "10.1088/1361-648X/aa680e",
        "license": "LGPL-2.1-or-later",
        "license_source": "ase pip metadata "
        "(pip show ase, License-Expression: LGPL-2.1-or-later)",
        "url": "https://ase-lib.org",
    },
}

# Per-representation overrides: a code can serve nodes through DIFFERENT methods, and a
# node's citation must name the method that actually produced it. Keyed by
# (representation_name, node id as it appears on the map); each value meets the
# same bar as a CODE_CREDITS entry. build_codes applies these after the
# code-level credit, and the enforcement test fails on an override that points
# at a representation/node pair not present on the map.
PER_NODE_CREDITS: dict[tuple[str, str], dict] = {
    ("qe", "BallisticConductance"): {
        "name": "Quantum ESPRESSO",
        "citation": "A. Smogunov, A. Dal Corso, and E. Tosatti, Ballistic "
        "conductance of magnetic Co and Ni nanowires with ultrasoft "
        "pseudopotentials, Phys. Rev. B 70, 045417 (2004)",
        "doi": "10.1103/PhysRevB.70.045417",
        "license": "GPL-2.0-or-later",
        "license_source": "q-e/LICENSE (vendored clone, GPL v2); README.md at "
        "qe-7.5 grants version 2 or any later version (read 2026-11-18); "
        "PWCOND ships inside Quantum ESPRESSO under the same GPL-2.0-or-later grant",
        "url": "https://www.quantum-espresso.org",
    },
}
