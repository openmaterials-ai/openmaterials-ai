"""Golden eval: run the REAL pipeline live against the FROZEN golden copy of
the openmaterials paper (tests/golden/openmaterials-golden.pdf) and
score it against the expected set built from the extracted text.

Skipped without an API key so the suite is green with and without a key. When a
key is present, this makes a handful of claude-opus-4-8 calls (that is what the
key is for). Acceptance (from the spec):
  - recall >= 0.8 on the expected set (expected values detected AND mapped to the
    right node),
  - zero hallucinated quotes surviving validation,
  - every recovered known value flagged DUPLICATE by the deterministic stage 4.

The scoring helpers are pure and importable; the live test that drives the API
is guarded by the skip.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pytest

from omai.paper_parser import run_pipeline
from omai.paper_parser.env import has_key, load_env

_REPO_ROOT = Path(__file__).resolve().parents[1]
_PDF = _REPO_ROOT / "tests" / "golden" / "openmaterials-golden.pdf"
# Frozen 2026-07-12 (104-node era; all 8 expected values verified present).
# The living docs/openmaterials.pdf keeps evolving with the map counts, so
# pinning the eval to it made the golden silently drift; the frozen copy
# makes the eval reproducible forever.
# 2026-07-13: the two measurement entries (Si 156, Ge 60.2) re-pointed to the
# method-neutral ThermalConductivity node, following the 2026-07-12 instance
# migration (a measurement reports the observable, not a solver route); the
# instances they must duplicate now live on that node.
_EXPECTED = _REPO_ROOT / "tests" / "golden" / "openmaterials-expected.json"


def load_expected() -> dict:
    return json.loads(_EXPECTED.read_text())


def _material_key(m: str) -> str:
    # Reuse the pipeline's material normalization so scoring aliases element
    # names (silicon->si) exactly as the dedup gate does.
    from omai.paper_parser.validate import _norm_material
    return _norm_material(m)


def score_run(result, expected: dict) -> dict:
    """Score a PipelineResult against the expected set. Pure function.

    An expected value is 'recovered' when some surviving claim maps to the same
    node id, the same (loose) material key, and an approximately equal value.
    Precision is over surviving, non-unmappable claims: a claim is 'correct' if
    it matches some expected entry OR its quote is verified and its node
    resolves (a real, gated claim even if not in the small expected set).
    """
    surviving = [(m, v) for m, v in zip(result.mapped, result.validations) if v.survives]

    recovered = []
    for exp in expected["expected"]:
        found = None
        for m, v in surviving:
            if m.node_id != exp["node_id"]:
                continue
            if _material_key(m.material) != _material_key(exp["material"]):
                continue
            fv = _to_float(m.detected.value_text)
            if fv is None:
                continue
            if math.isclose(fv, exp["value"], rel_tol=1e-2, abs_tol=1e-6):
                found = (m, v)
                break
        recovered.append({"expected": exp, "recovered": found is not None,
                          "duplicate": bool(found and found[1].duplicate)})

    n_expected = len(expected["expected"])
    n_recovered = sum(1 for r in recovered if r["recovered"])
    recall = n_recovered / n_expected if n_expected else 0.0

    # Every recovered known must be flagged DUPLICATE (already on the map).
    # An entry marked expect_duplicate false prints a value the map has since
    # corrected (Ge 60.2 in the frozen PDF, 60 committed), so it is recovered
    # but not flagged DUPLICATE.
    all_recovered_dup = all(r["duplicate"] for r in recovered
                            if r["recovered"] and r["expected"].get("expect_duplicate", True))

    # Zero hallucinated quotes surviving: by construction, VALIDATE kills any
    # claim whose quote is not verbatim in the corpus, so no surviving claim can
    # carry an unverified quote. Assert it directly as a proof.
    hallucinated_surviving = sum(1 for _m, v in surviving if not v.quote_ok)

    return {
        "recall": recall,
        "n_expected": n_expected,
        "n_recovered": n_recovered,
        "all_recovered_flagged_duplicate": all_recovered_dup,
        "hallucinated_quotes_surviving": hallucinated_surviving,
        "surviving_total": len(surviving),
        "recovered_detail": recovered,
        "stage_kills": result.stage_kills,
    }


def _to_float(value_text):
    try:
        return float(str(value_text).strip())
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------
# Offline sanity: the expected set is well-formed and only lists present values
# --------------------------------------------------------------------------
def test_expected_set_is_wellformed():
    exp = load_expected()
    assert exp["acceptance"]["recall_min"] == 0.8
    assert len(exp["expected"]) >= 6
    from omai.paper_parser import validate
    name_to_uid = validate.build_name_to_uid()
    for e in exp["expected"]:
        assert e["node_id"] in name_to_uid, e["node_id"]
        assert "value" in e and "value_text" in e


def test_expected_values_are_committed_duplicates():
    """Every expected value must already exist as a committed instance (so the
    DUPLICATE gate can trip). Offline: no API needed."""
    from omai.paper_parser import validate
    exp = load_expected()
    idx = validate.load_instance_index()
    name_to_uid = validate.build_name_to_uid()
    for e in exp["expected"]:
        uid = name_to_uid[e["node_id"]]
        hit = validate.is_duplicate(uid, e["material"], e["value"], idx)
        assert hit is not None, f"{e['node_id']} {e['material']} {e['value']} not committed"


# --------------------------------------------------------------------------
# Offline public golden tests: section splitting, bounded 1-hop subgraphs,
# and public compatible/recommended code resolution grounded in frozen,
# attributable public sources. Every golden claim runs through real
# validate.validate_claim AND asserts its printed value_text and printed unit
# appear verbatim inside its cited quote (zero synthetic prose or fabricated
# value assignments, zero private identifiers).
# --------------------------------------------------------------------------
def _validated_golden_claim(
    index: int,
    node_id: str,
    quote: str,
    pages: list[int],
    *,
    corpus_text: str,
    material: str,
    value_text: str,
    printed_unit: str,
    expected_span: str,
    unit_in_span: bool = True,
    material_token: str | None = None,
    expected_unit_kind: str | None = None,
) -> dict:
    import re
    from omai.paper_parser import catalog, validate

    assert value_text.strip(), "value_text must be non-empty"
    assert printed_unit.strip(), "printed_unit must be non-empty"
    assert expected_span.strip(), "expected_span must be non-empty"

    norm_q = validate.normalize_quote(quote)
    norm_val = validate.normalize_quote(value_text)
    norm_unit = validate.normalize_quote(printed_unit)
    norm_span = validate.normalize_quote(expected_span)

    assert norm_span in norm_q, (
        f"paired expected_span {expected_span!r} missing from golden quote {quote!r}"
    )
    assert re.search(rf"(?<![A-Za-z0-9._^+-]){re.escape(norm_val)}(?![A-Za-z0-9._^+-])", norm_span), (
        f"complete printed value_text {value_text!r} missing from paired span {expected_span!r}"
    )
    unit_target = norm_span if unit_in_span else norm_q
    unit_pattern = (
        rf"(?<![A-Za-z0-9*/^_-]){re.escape(norm_unit)}(?![A-Za-z0-9*/^_-])"
        if unit_in_span
        else rf"\bin\s+{re.escape(norm_unit)}(?![A-Za-z0-9*/^_-])"
    )
    assert re.search(unit_pattern, unit_target), (
        f"complete printed unit {printed_unit!r} missing from {'paired span' if unit_in_span else 'shared-unit quote'}"
    )
    if material_token is not None:
        norm_mat = validate.normalize_quote(material_token)
        assert norm_mat and norm_mat in norm_span, (
            f"material token {material_token!r} missing from paired span {expected_span!r}"
        )
        assert _material_key(material) == _material_key(material_token), (
            f"material {material!r} does not match expected material_token {material_token!r}"
        )

    name_to_uid = validate.build_name_to_uid()
    cat_by_id = {r["id"]: r for r in catalog.build_node_catalog()}
    v = validate.validate_claim(
        node_id=node_id,
        printed_unit=printed_unit,
        value=float(value_text),
        cited_text=quote,
        material=material,
        corpus_text=corpus_text,
        name_to_uid=name_to_uid,
        catalog_by_id=cat_by_id,
        instance_index=[],
    )
    assert v.survives and v.node_ok and v.quote_ok and v.value_ok, (
        f"golden claim failed deterministic validation: kills={v.kills}"
    )
    if expected_unit_kind is not None:
        assert v.unit["kind"] == expected_unit_kind, v.unit

    return {
        "index": index,
        "node_id": node_id,
        "kind": "value",
        "material": material,
        "value_text": value_text,
        "unit": printed_unit,
        "quote": quote,
        "pages": pages,
        "validation": {
            "node_ok": v.node_ok,
            "quote_ok": v.quote_ok,
            "value_ok": v.value_ok,
            "unit": v.unit,
            "survives": v.survives,
            "kills": v.kills,
            "duplicate": None,
        },
        "review": {"verdict": "confirmed"},
    }


# Frozen verbatim excerpts extracted from tests/golden/openmaterials-golden.pdf
# (pages 14, 44, and 56) so offline CI runs with or without pypdf installed;
# when pypdf is installed, the test reads tests/golden/openmaterials-golden.pdf
# directly and verifies every quote and heading filter against the 57-page PDF.
_OPENMATERIALS_VERBATIM_PAGES = {
    14: (
        "15 Status and build order\n"
        "Today's map is one hundred nineteen change records past v1, its frozen genesis version: 99\n"
        "typed quantities plus 3 promoted parameters, the symbolic formula on every relational edge, 28\n"
        "representations mapped (kaldo 34 variables, phono3py 31, phonopy 22, pymatgen 22, ShengBTE\n"
        "20, mp-api 13, QE 13, LAMMPS 12, VASP 9, GPUMD 8, pycalphad 7, i-PI 4, and a further\n"
        "sixteen codes and mat-* / chem-* skills at five or fewer each), and real instances computed\n"
        "through the framework: cross-code silicon thermal conductivity (Tersoff potential, 8x8x8 mesh,\n"
        "300 K: kaldo 19.46 RTA and 26.91 direct, phono3py 16.74 RTA and 24.30 direct, in W/m K)\n"
        "plus an LGPS activation energy (0.152 eV) from the materials domain. It is live and browsable\n"
        "as an interactive map.\n"
    ),
    44: (
        "34 Where the map is today\n"
        "The two measurements are the Glassbrenner-Slack 1964 steady-state thermal conductivities of\n"
        "bulk single-crystal silicon (156 W/(m K)) and germanium (60.2 W/(m K)) at 300 K and\n"
        "natural isotopic abundance.\n"
    ),
    56: (
        "C.5 Step 5: Instance records\n"
        "Example: the LGPS activation energy (0.152 eV) from the catalog was written as\n"
        "docs/data/instances/lgps-activationenergy-atomisticskills-mat-diffusion-analysis-lgps.json\n"
        'with variable="ActivationEnergy", source_kind="simulation", and conditions={"T range":\n'
        '"600-1000K", "potential": "MatPES-r2SCAN"}. The room-temperature conductivity (91.44\n'
        "mS/cm) was not recorded because RoomTemperatureConductivity is a catalog-only quantity\n"
        "with no operator node.\n"
    ),
}

# Fixed expectations keyed strictly by immutable committed_instance filename in
# tests/golden/openmaterials-expected.json:
#   committed_instance -> (node_id, material, value_text, printed_unit,
#                          expected_span, page, quote, unit_in_span, material_token)
_OPENMATERIALS_P14_QUOTE = (
    "300 K: kaldo 19.46 RTA and 26.91 direct, phono3py 16.74 RTA and 24.30 direct, in W/m K"
)
_OPENMATERIALS_P44_QUOTE = (
    "bulk single-crystal silicon (156 W/(m K)) and germanium (60.2 W/(m K)) at 300 K"
)
_OPENMATERIALS_EXPECTED_BY_INSTANCE = {
    "si-thermalconductivity-bte-solver-rta-kaldo.json": (
        "ThermalConductivity[bte_solver=rta]", "Si", "19.46", "W/m K",
        "kaldo 19.46 RTA", 14, _OPENMATERIALS_P14_QUOTE, False, None,
    ),
    "si-thermalconductivity-bte-solver-rta-phono3py.json": (
        "ThermalConductivity[bte_solver=rta]", "Si", "16.74", "W/m K",
        "phono3py 16.74 RTA", 14, _OPENMATERIALS_P14_QUOTE, False, None,
    ),
    "si-thermalconductivity-bte-solver-direct-inverse-phono3py.json": (
        "ThermalConductivity[bte_solver=direct_inverse]", "Si", "24.30", "W/m K",
        "and 24.30 direct, in W/m K", 14, _OPENMATERIALS_P14_QUOTE, True, None,
    ),
    "si-thermalconductivity-bte-solver-direct-inverse-kaldo.json": (
        "ThermalConductivity[bte_solver=direct_inverse]", "Si", "26.91", "W/m K",
        "and 26.91 direct, phono3py", 14, _OPENMATERIALS_P14_QUOTE, False, None,
    ),
    "si-thermalconductivity-bte-solver-direct-inverse-glassbrenner-slack-1964.json": (
        "ThermalConductivity", "Si", "156", "W/(m K)",
        "silicon (156 W/(m K))", 44, _OPENMATERIALS_P44_QUOTE, True, "silicon",
    ),
    "ge-thermalconductivity-bte-solver-direct-inverse-glassbrenner-slack-1964.json": (
        "ThermalConductivity", "Ge", "60.2", "W/(m K)",
        "germanium (60.2 W/(m K))", 44, _OPENMATERIALS_P44_QUOTE, True, "germanium",
    ),
    "lgps-electricalconductivity-carrier-ionic-atomisticskills-mat-diffusion-analysis-lgps.json": (
        "ElectricalConductivity[carrier=ionic]", "LGPS", "91.44", "mS/cm",
        "conductivity (91.44 mS/cm)", 56,
        "The room-temperature conductivity (91.44 mS/cm)", True, None,
    ),
    "lgps-activationenergy-atomisticskills-mat-diffusion-analysis-lgps.json": (
        "ActivationEnergy", "LGPS", "0.152", "eV",
        "LGPS activation energy (0.152 eV)", 56,
        "Example: the LGPS activation energy (0.152 eV)", True, "LGPS",
    ),
}


def test_offline_golden_openmaterials_pdf_sections_and_codes():
    """Golden offline test grounded in tests/golden/openmaterials-golden.pdf
    and tests/golden/openmaterials-expected.json using independent fixed
    expectations keyed by committed_instance."""
    from omai.paper_parser import build_sections_offline

    exp = load_expected()
    assert len(exp["expected"]) == len(_OPENMATERIALS_EXPECTED_BY_INSTANCE)
    assert {item["committed_instance"] for item in exp["expected"]} == set(
        _OPENMATERIALS_EXPECTED_BY_INSTANCE
    )

    try:
        from omai.paper_parser.ingest import read_pdf
        pdf_pages = list(read_pdf(_PDF).pages)
        using_real_pdf = True
    except ImportError:
        pdf_pages = [""] * 57
        for pno, text in _OPENMATERIALS_VERBATIM_PAGES.items():
            pdf_pages[pno - 1] = text
        using_real_pdf = False

    claims = []
    for i, item in enumerate(exp["expected"]):
        (
            exp_node, exp_mat, exp_val, printed_unit,
            expected_span, pno, quote, unit_in_span, mat_tok,
        ) = _OPENMATERIALS_EXPECTED_BY_INSTANCE[item["committed_instance"]]
        assert item["node_id"] == exp_node
        assert item["material"] == exp_mat
        assert item["value_text"] == exp_val
        claims.append(_validated_golden_claim(
            i, item["node_id"], quote, [pno],
            corpus_text=pdf_pages[pno - 1],
            material=item["material"],
            value_text=item["value_text"],
            printed_unit=printed_unit,
            expected_span=expected_span,
            unit_in_span=unit_in_span,
            material_token=mat_tok,
            expected_unit_kind="match",
        ))

    sections = build_sections_offline(pdf_pages, claims)
    by_title = {s["title"]: s for s in sections}

    if using_real_pdf:
        titles = [s["title"] for s in sections]
        assert not any(t.startswith("Contents") for t in titles)
        assert not any(t.endswith(" 14") or t.endswith(" 43") for t in titles)
        assert not any(t.startswith("7. Correctness") for t in titles)
        assert not any(t.startswith("4. Gauge-group") for t in titles)
        assert not any(t.startswith("3. The Quantum ESPRESSO") for t in titles)

    # Section 15 (p. 14): cross-code summary names both kaldo and phono3py -> unattributed.
    s15 = by_title["15 Status and build order"]
    assert set(s15["target_nodes"]) == {
        "ThermalConductivity[bte_solver=direct_inverse]",
        "ThermalConductivity[bte_solver=rta]",
    }
    assert s15["recommended_code"] is None
    assert len(s15["subgraph"]["nodes"]) <= 8
    assert s15["subgraph"]["edges"], "expected actual 1-hop graph edges"
    assert {"kaldo", "phono3py", "shengbte", "almabte", "gpumd"} <= {
        c["id"] for c in s15["compatible_codes"]
    }

    # Section 34 (p. 44): Glassbrenner-Slack experimental measurements -> unattributed.
    s34 = by_title["34 Where the map is today"]
    assert s34["target_nodes"] == ["ThermalConductivity"]
    assert s34["recommended_code"] is None
    assert s34["attribution_status"] == "unattributed"
    assert {"kaldo", "phono3py", "gpumd"} <= {c["id"] for c in s34["compatible_codes"]}

    # Appendix C.5 (p. 56): LGPS activation energy + ionic conductivity.
    sc5 = by_title["C.5 Step 5: Instance records"]
    assert set(sc5["target_nodes"]) == {
        "ActivationEnergy",
        "ElectricalConductivity[carrier=ionic]",
    }
    assert "pymatgen-analysis-diffusion" in {c["id"] for c in sc5["compatible_codes"]}


def test_offline_golden_mcg_homepage_hou_2025_committed_instance():
    """Traceable golden test for MCG homepage paper Hou et al., Nat. Commun.
    16, 9506 (2025), doi:10.1038/s41467-025-64579-5, loading the verbatim UPS
    caption excerpt from committed docs/data/instances/."""
    from omai.paper_parser import build_sections_offline

    inst_path = (
        _REPO_ROOT / "docs" / "data" / "instances"
        / "mos2-pristine-workfunction-paper-memtransistor-2025-hou.json"
    )
    inst = json.loads(inst_path.read_text(encoding="utf-8"))
    detail = inst["source"]["detail"]
    quote = detail.split('"', 2)[1]
    assert "3.38 eV to 3.94 eV" in quote
    assert "doi:10.1038/s41467-025-64579-5" in detail

    pages = [f"Results\nFig. 3. {quote}\n"]
    claims = [
        _validated_golden_claim(
            0, inst["lineage"]["node"], quote, [1],
            corpus_text=pages[0],
            material=inst["lineage"]["material"],
            value_text="3.38",
            printed_unit="eV",
            expected_span="from 3.38 eV",
            expected_unit_kind="match",
        ),
        _validated_golden_claim(
            1, inst["lineage"]["node"], quote, [1],
            corpus_text=pages[0],
            material="MoS2 (oxygen-plasma treated)",
            value_text="3.94",
            printed_unit="eV",
            expected_span="to 3.94 eV",
            expected_unit_kind="match",
        ),
    ]
    secs = build_sections_offline(pages, claims)
    assert len(secs) == 1
    assert secs[0]["target_nodes"] == ["WorkFunction"]
    assert secs[0]["recommended_code"] is None
    assert secs[0]["attribution_status"] == "unattributed"
    assert len(secs[0]["subgraph"]["nodes"]) <= 8
    from omai.evidence import REGISTRY
    from omai.snapshots import public as is_public
    reg_codes = json.loads(REGISTRY.read_text(encoding="utf-8"))["code"]
    assert all(is_public(reg_codes[c["id"]]) for c in secs[0]["compatible_codes"])


def test_offline_golden_committed_public_ptse2_2021():
    """Traceable golden test grounded in committed public instance
    docs/data/instances/ptse2-bulk-thermalconductivity-paper-ptse2-2021-donadio-bte-crossplane.json
    (arXiv:2111.13395): preserves original section relationship (values on p. 13
    Results, code name in p. 23 Methods) without fabricating values on p. 23."""
    from omai.paper_parser import build_sections_offline

    inst_path = (
        _REPO_ROOT / "docs" / "data" / "instances"
        / "ptse2-bulk-thermalconductivity-paper-ptse2-2021-donadio-bte-crossplane.json"
    )
    inst = json.loads(inst_path.read_text(encoding="utf-8"))
    detail = inst["source"]["detail"]
    parts = detail.split('"')
    results_quote = parts[1]
    method_quote = parts[3]
    assert "arXiv:2111.13395" in detail
    assert "2.84 Wm-1K-1" in results_quote and "39.0 Wm-1K-1" in results_quote

    pages = [
        f"Results\n{results_quote}.\n",
        f"Methods\n{method_quote}.\n",
    ]
    claims = [
        _validated_golden_claim(
            0, inst["lineage"]["node"], results_quote, [1],
            corpus_text=pages[0],
            material=inst["lineage"]["material"],
            value_text="2.84",
            printed_unit="Wm-1K-1",
            expected_span="kz = 2.84 Wm-1K-1",
            expected_unit_kind="unresolved",
        ),
        _validated_golden_claim(
            1, inst["lineage"]["node"], results_quote, [1],
            corpus_text=pages[0],
            material=inst["lineage"]["material"],
            value_text="39.0",
            printed_unit="Wm-1K-1",
            expected_span="kr = 39.0 Wm-1K-1",
            expected_unit_kind="unresolved",
        ),
    ]
    secs = build_sections_offline(pages, claims)
    assert [s["title"] for s in secs] == ["Results", "Methods"]
    assert secs[0]["target_nodes"] == ["ThermalConductivity[bte_solver=direct_inverse]"]
    assert secs[0]["recommended_code"] is None
    assert secs[0]["attribution_status"] == "unattributed"
    assert {"kaldo", "phono3py", "shengbte", "almabte", "gpumd"} <= {
        c["id"] for c in secs[0]["compatible_codes"]
    }
    assert len(secs[0]["subgraph"]["nodes"]) <= 8
    assert secs[0]["subgraph"]["edges"]
    assert secs[1]["target_nodes"] == []
    assert secs[1]["recommended_code"] is None


def test_offline_golden_public_zenodo_24978397_verification_archive():
    """Traceable open-access CC-BY-4.0 Zenodo validation fixture:
    Joseph Corey, 'Open Verification Dataset: Unified Anharmonic Thermal
    Transport and Electronic Band-Gap Screening Across Inorganic Semiconductors',
    doi:10.5281/zenodo.24978397 (https://zenodo.org/records/24978397, CC-BY-4.0,
    accompanying ChemRxiv preprint doi:10.26434/chemrxiv.15013733/v1).
    Excerpt pinned verbatim from Zenodo API metadata.description."""
    from omai.paper_parser import build_sections_offline

    zenodo_desc = (
        "Weights-free open verification archive accompanying "
        '"Unified Anharmonic Thermal Transport and Electronic Band-Gap Screening '
        'Across Inorganic Semiconductors" (Joseph Corey, Renorm Sciences, Inc., December 2026). '
        "Contains 1,289 open verification files including relaxed CIF crystal structures, "
        "plane-wave Quantum ESPRESSO (PBE, HSE06, relativistic SOC) input/output files across "
        "14 flagship semiconductors, and direct Kohn-Sham DFT phono3py + Wigner two-channel "
        "anharmonic thermal conductivity verification datasets for B2O3-II (70.5 W/m*K), "
        "gamma-LiBO2 (23.5 W/m*K), R3m CsK2Sb, and Cs2RbSb."
    )
    pages = [f"1. Verification Archive\n{zenodo_desc}\n"]
    quote = (
        "direct Kohn-Sham DFT phono3py + Wigner two-channel anharmonic thermal conductivity "
        "verification datasets for B2O3-II (70.5 W/m*K), gamma-LiBO2 (23.5 W/m*K)"
    )
    claims = [
        _validated_golden_claim(
            0, "ThermalConductivity", quote, [1],
            corpus_text=pages[0],
            material="B2O3-II",
            value_text="70.5",
            printed_unit="W/m*K",
            expected_span="B2O3-II (70.5 W/m*K)",
            material_token="B2O3-II",
            expected_unit_kind="unresolved",
        ),
        _validated_golden_claim(
            1, "ThermalConductivity", quote, [1],
            corpus_text=pages[0],
            material="gamma-LiBO2",
            value_text="23.5",
            printed_unit="W/m*K",
            expected_span="gamma-LiBO2 (23.5 W/m*K)",
            material_token="gamma-LiBO2",
            expected_unit_kind="unresolved",
        ),
    ]
    secs = build_sections_offline(pages, claims)
    assert len(secs) == 1
    assert secs[0]["target_nodes"] == ["ThermalConductivity"]
    assert secs[0]["recommended_code"] is None
    assert secs[0]["attribution_status"] == "unattributed"
    assert {"phono3py", "kaldo", "gpumd", "shengbte", "almabte"} <= {
        c["id"] for c in secs[0]["compatible_codes"]
    }
    assert len(secs[0]["subgraph"]["nodes"]) <= 8
    assert secs[0]["subgraph"]["edges"]


# --------------------------------------------------------------------------
# Live golden run (skipped without a key)
# --------------------------------------------------------------------------
def _key_available() -> bool:
    load_env()
    return has_key()


def _golden_runs() -> int:
    """How many full-pipeline runs the acceptance test performs.

    Defaults to 1 to keep CI cost sane. Set GOLDEN_RUNS=3 (or any N>=1) to enable
    STABILITY mode: the pipeline runs N times and the test requires the MINIMUM
    recall across all runs to clear the bar (proving the ensemble killed the
    run-to-run recall variance, not just that one lucky run passed).
    """
    try:
        n = int(os.environ.get("GOLDEN_RUNS", "1"))
    except ValueError:
        n = 1
    return max(1, n)


@pytest.mark.skipif(not _key_available(), reason="no ANTHROPIC_API_KEY; live golden run skipped")
def test_golden_acceptance(tmp_path):
    expected = load_expected()
    recall_min = expected["acceptance"]["recall_min"]
    runs = _golden_runs()

    recalls: list[float] = []
    for run_i in range(runs):
        result = run_pipeline(_PDF, proposals_dir=tmp_path, write=True)
        scores = score_run(result, expected)

        # Report (visible with -s)
        ensemble = result.proposal.get("ensemble", {})
        print(f"\nGOLDEN SCORES (run {run_i + 1}/{runs}):", json.dumps({
            **{k: scores[k] for k in (
                "recall", "n_expected", "n_recovered",
                "all_recovered_flagged_duplicate",
                "hallucinated_quotes_surviving", "surviving_total", "stage_kills")},
            "ensemble": ensemble,
            "cache_read_input_tokens": result.cache_read_input_tokens,
        }, indent=2))

        # These invariants must hold on EVERY run.
        assert scores["hallucinated_quotes_surviving"] == 0, (
            f"run {run_i + 1}: a hallucinated quote survived validation")
        assert scores["all_recovered_flagged_duplicate"], (
            f"run {run_i + 1}: a recovered known was not flagged DUPLICATE by stage 4")
        recalls.append(scores["recall"])

    # STABILITY: the worst run must still clear the bar.
    min_recall = min(recalls)
    print(f"\nGOLDEN STABILITY: recalls={recalls} min={min_recall:.3f} "
          f"threshold={recall_min}")
    assert min_recall >= recall_min, (
        f"min recall {min_recall:.2f} across {runs} run(s) below {recall_min} "
        f"(recalls={recalls})")
