"""Tests for the SIESTA numerical atomic-orbital DFT representation."""
from __future__ import annotations

import json
from pathlib import Path

from omai import briefs
from omai.dft_ground_state.representation.siesta import (
    SIESTA_FORCES,
    SIESTA_STRESS,
    SIESTA_TOTAL_ENERGY,
)
from omai.map_data import DOMAINS, build_codes
from omai.representation.credits import CODE_CREDITS

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_UNITS = {
    "Structure": None,
    "TotalEnergy": "ev",
    "Forces": "eV_per_A",
    "Stress": "eV_per_A3",
}


def test_siesta_representation_reuses_four_existing_nodes():
    codes = build_codes(DOMAINS)
    assert "siesta" in codes
    si = codes["siesta"]
    assert set(si) == set(EXPECTED_UNITS)
    for node_id, expected_unit in EXPECTED_UNITS.items():
        assert si[node_id]["unit"] == expected_unit, node_id


def test_siesta_credits_brief_and_anchors():
    cr = CODE_CREDITS["siesta"]
    assert cr["name"] == "SIESTA"
    assert cr["license"] == "GPL-3.0-only"
    assert cr["doi"] == "10.1088/0953-8984/14/11/302"  # siesta_init.F:272
    assert briefs.validate(briefs.load("siesta")) == []
    assert "write_subs.F:229-231" in SIESTA_STRESS.code_api["sigma"]
    assert "tensile-positive" in SIESTA_STRESS.code_api["sigma"]
    assert "iofa.f90:43-51" in SIESTA_FORCES.code_api["F"]
    assert "'siesta: FreeEng ='" in SIESTA_TOTAL_ENERGY.code_api["E_tot"]


def test_siesta_scan_matches_mapped_nodes_and_adds_zero_new_nodes():
    scan = json.loads((ROOT / "scans" / "siesta.json").read_text(encoding="utf-8"))
    assert scan["code"] == "siesta"
    assert scan["non_duplication_audit"]["new_nodes_added"] == 0
    assert scan["non_duplication_audit"]["new_edges_added"] == 0
    graph = json.loads((ROOT / "docs" / "data" / "graph.json").read_text(encoding="utf-8"))
    uid_by_id = {n["id"]: n["uid"] for n in graph["nodes"]}
    scanned_ids = set()
    for row in scan["non_duplication_audit"]["reused_nodes"]:
        nid = row["node_id"]
        scanned_ids.add(nid)
        assert uid_by_id[nid] == row["node_uid"], nid
        assert EXPECTED_UNITS[nid] == row["unit"], nid
    assert scanned_ids == set(EXPECTED_UNITS)


def test_siesta_serves_the_free_energy_the_forces_differentiate():
    # FreeE = Etot - kB*T*Entropy (m_energies.F90:167), default 300 K
    # Fermi-Dirac (read_options.F90:1020), forces are dFreeE/dR (manual 531-534)
    notes = SIESTA_TOTAL_ENERGY.notes
    assert "m_energies.F90:167" in notes
    assert "Electronic_structure.tex:531-534" in notes
    assert "'siesta: Total =' (Src/write_subs.F:627)" in notes and "not this node" in notes
    assert "Electronic_structure.tex:531-534" in SIESTA_FORCES.notes


def test_siesta_forces_come_from_the_fa_file_not_stdout():
    notes = SIESTA_FORCES.notes
    # stdout rows need Write.Forces (read_options.F90:1858), the final block
    # needs fmax > MD.MaxForceTol (write_subs.F:817-822)
    assert "read_options.F90:1858" in notes and "write_subs.F:817-822" in notes
    assert ".FAC" in notes and "not served" in notes


def test_siesta_conditions_and_scope():
    import omai.dft_ground_state.representation.siesta as si

    for spec in (si.SIESTA_STRUCTURE, si.SIESTA_TOTAL_ENERGY, si.SIESTA_FORCES, si.SIESTA_STRESS):
        assert spec.notes.endswith(si.CONDITIONS), spec.space.name
    for key in ("SHA-256", "XC.functional", "PAO.BasisSize", "MeshCutoff",
                "kgrid.MonkhorstPack", "kgrid.Cutoff", "kgrid.File", "%include", "User.Basis",
                "MD.Steps 0", "MD.UseSaveXV", "Final energy", "AtomicCoordinatesFormat",
                "ElectronicTemperature", "OccupationFunction",
                "Spin", "SolutionMethod", "DFTD3", "EggBoxRemove", "TranSiesta"):
        assert key in si.CONDITIONS, key
    assert "periodic in three" in SIESTA_STRESS.notes
    assert "state_analysis.F:160-171" in SIESTA_STRESS.notes


def test_siesta_rendered_text_has_no_internal_wording():
    brief = briefs.load("siesta")
    text = " ".join(
        [brief["claim"], brief["hero"]["text"]]
        + [f["text"] for f in brief["features"]]
        + [d["text"] for d in brief["detail"]]
        + [a["text"] for a in brief["applications"]]
    )
    for phrase in ("map identit", "zero new", "strictly localized"):
        assert phrase not in text, phrase
    # every line number names its file
    import re

    assert not re.search(r"\(line \d+", text)


def test_siesta_structure_records_the_coordinate_unit_and_cell_form():
    from omai.dft_ground_state.representation.siesta import SIESTA_STRUCTURE

    api = SIESTA_STRUCTURE.code_api["structure"]
    # coordinates default to Bohr (coor.F:74-75), LatticeParameters can
    # replace LatticeVectors (redcel.F:51-53)
    assert "AtomicCoordinatesFormat" in api and "coor.F:74-75" in api
    assert "LatticeParameters" in api and "redcel.F:51-53" in api
    assert "Bohr" in SIESTA_STRUCTURE.notes


def test_siesta_serves_completed_single_point_runs_only():
    import omai.dft_ground_state.representation.siesta as si

    # one geometry only for idyn 0 with MD.Steps 0 (siesta_init.F:687-689)
    assert "siesta_init.F:687-689" in si.__doc__
    assert "struct_init.F:84-86" in si.__doc__
    # the decomposition also prints at the first SCF step (write_subs.F:337)
    assert "Src/write_subs.F:611" in SIESTA_TOTAL_ENERGY.code_api["E_tot"]
    assert "kpoint_t.F90:132-153,264-286" in si.__doc__


def test_siesta_scan_and_index_carry_no_bare_line_numbers():
    import re

    for rel in ("scans/siesta.md", "scans/siesta.json", "index/codes/siesta.json"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not re.search(r"\(line \d+\)", text), rel


def test_siesta_unconverged_scf_is_not_served():
    import omai.dft_ground_state.representation.siesta as si

    # SCF.MustConverge false only warns 'SCF_NOT_CONV' and still reaches the
    # final block (read_options.F90:474, siesta_forces.F90:605-623)
    assert "SCF.MustConverge true" in si.CONDITIONS
    assert "no 'SCF_NOT_CONV' line" in si.CONDITIONS
    assert "siesta_forces.F90:605-623" in si.__doc__
    for spec in (si.SIESTA_TOTAL_ENERGY, si.SIESTA_FORCES, si.SIESTA_STRESS):
        assert "SCF_NOT_CONV" in spec.notes, spec.space.name


def test_siesta_rendered_citation_has_no_source_paths():
    import re

    citation = CODE_CREDITS["siesta"]["citation"]
    assert not re.search(r"Src/|\.F:\d|\.F90:\d", citation)
    assert citation.rstrip().endswith("doi:10.1063/5.0005077")
    assert "siesta_init.F:272" in CODE_CREDITS["siesta"]["license_source"]
