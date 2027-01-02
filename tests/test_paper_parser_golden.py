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
# attributable public sources (zero synthetic prose, zero private identifiers).
# --------------------------------------------------------------------------
def _eligible_claim(index: int, node_id: str, quote: str, pages: list[int],
                    *, material: str = "Si", value_text: str = "1.0",
                    unit: str = "W/(m K)") -> dict:
    return {
        "index": index,
        "node_id": node_id,
        "kind": "value",
        "material": material,
        "value_text": value_text,
        "unit": unit,
        "quote": quote,
        "pages": pages,
        "validation": {"survives": True, "kills": [], "duplicate": None},
        "review": {"verdict": "confirmed"},
    }


# Frozen verbatim excerpts extracted from tests/golden/openmaterials-golden.pdf
# (pages 14, 44, and 56) so offline CI runs with or without pypdf installed;
# when pypdf is installed, the test also reads tests/golden/openmaterials-golden.pdf
# directly and verifies every quote with validate.quote_verified against the PDF.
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


def test_offline_golden_openmaterials_pdf_sections_and_codes():
    """Golden offline test grounded in tests/golden/openmaterials-golden.pdf
    and tests/golden/openmaterials-expected.json using verbatim PDF quotes."""
    from omai.paper_parser import build_sections_offline, validate

    exp = load_expected()
    # Verbatim substrings present in tests/golden/openmaterials-golden.pdf
    # covering all 8 entries in tests/golden/openmaterials-expected.json.
    quote_map = {
        (19.46, "ThermalConductivity[bte_solver=rta]"): (
            "300 K: kaldo 19.46 RTA and 26.91 direct, phono3py 16.74 RTA and 24.30 direct, in W/m K",
            14,
        ),
        (16.735, "ThermalConductivity[bte_solver=rta]"): (
            "300 K: kaldo 19.46 RTA and 26.91 direct, phono3py 16.74 RTA and 24.30 direct, in W/m K",
            14,
        ),
        (24.301, "ThermalConductivity[bte_solver=direct_inverse]"): (
            "300 K: kaldo 19.46 RTA and 26.91 direct, phono3py 16.74 RTA and 24.30 direct, in W/m K",
            14,
        ),
        (26.908, "ThermalConductivity[bte_solver=direct_inverse]"): (
            "300 K: kaldo 19.46 RTA and 26.91 direct, phono3py 16.74 RTA and 24.30 direct, in W/m K",
            14,
        ),
        (156.0, "ThermalConductivity"): (
            "bulk single-crystal silicon (156 W/(m K)) and germanium (60.2 W/(m K)) at 300 K",
            44,
        ),
        (60.0, "ThermalConductivity"): (
            "bulk single-crystal silicon (156 W/(m K)) and germanium (60.2 W/(m K)) at 300 K",
            44,
        ),
        (91.44, "ElectricalConductivity[carrier=ionic]"): (
            "The room-temperature conductivity (91.44 mS/cm)",
            56,
        ),
        (0.152, "ActivationEnergy"): (
            "Example: the LGPS activation energy (0.152 eV)",
            56,
        ),
    }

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
        quote, pno = quote_map[(item["value"], item["node_id"])]
        assert validate.quote_verified(quote, pdf_pages[pno - 1]), (
            f"golden quote failed quote_verified on page {pno}: {quote!r}"
        )
        claims.append(_eligible_claim(
            i, item["node_id"], quote, [pno],
            material=item["material"], value_text=item["value_text"], unit=item["unit"],
        ))

    sections = build_sections_offline(pdf_pages, claims)
    by_title = {s["title"]: s for s in sections}

    if using_real_pdf:
        # Table-of-contents lines with trailing page numbers or dot leaders are excluded.
        assert not any(s["title"].startswith("Contents") for s in sections)
        assert not any(s["title"].endswith(" 14") or s["title"].endswith(" 43") for s in sections)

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
    from omai.paper_parser import build_sections_offline, validate

    inst_path = (
        _REPO_ROOT / "docs" / "data" / "instances"
        / "mos2-pristine-workfunction-paper-memtransistor-2025-hou.json"
    )
    inst = json.loads(inst_path.read_text(encoding="utf-8"))
    detail = inst["source"]["detail"]
    # Extract the verbatim quoted caption from the committed record.
    quote = detail.split('"', 2)[1]
    assert "3.38 eV to 3.94 eV" in quote
    assert "doi:10.1038/s41467-025-64579-5" in detail

    pages = [
        "Results\n"
        f"Fig. 3. {quote}\n"
    ]
    assert validate.quote_verified(quote, pages[0])
    claims = [
        _eligible_claim(
            0, inst["lineage"]["node"], quote, [1],
            material=inst["lineage"]["material"],
            value_text=str(inst["lineage"]["values"]["value"]),
            unit=inst["lineage"]["values"]["units"],
        ),
    ]
    secs = build_sections_offline(pages, claims)
    assert len(secs) == 1
    assert secs[0]["target_nodes"] == ["WorkFunction"]
    # Experimental UPS measurement has no simulation code -> recommended_code None.
    assert secs[0]["recommended_code"] is None
    assert secs[0]["attribution_status"] == "unattributed"
    assert len(secs[0]["subgraph"]["nodes"]) <= 8
    # Only positively public registry codes may appear.
    from omai.evidence import REGISTRY
    from omai.snapshots import public as is_public
    reg_codes = json.loads(REGISTRY.read_text(encoding="utf-8"))["code"]
    assert all(is_public(reg_codes[c["id"]]) for c in secs[0]["compatible_codes"])


def test_offline_golden_committed_public_ptse2_2021_kaldo_attribution():
    """Traceable golden test grounded in committed public instance
    docs/data/instances/ptse2-bulk-thermalconductivity-paper-ptse2-2021-donadio-bte-crossplane.json
    (arXiv:2111.13395): verifies Results without code stays unattributed while
    Methods ('as implemented in kALDo') attributes kaldo."""
    from omai.paper_parser import build_sections_offline, validate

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
    assert "2.84" in results_quote and "kALDo" in method_quote

    pages = [
        f"Results\n{results_quote}.\n",
        f"Methods\n{method_quote}. {results_quote}.\n",
    ]
    assert validate.quote_verified(results_quote, pages[0])
    assert validate.quote_verified(method_quote, pages[1])
    claims = [
        _eligible_claim(
            0, inst["lineage"]["node"], results_quote, [1],
            material=inst["lineage"]["material"], value_text="2.84", unit="W/(m K)",
        ),
        _eligible_claim(
            1, inst["lineage"]["node"], method_quote, [2],
            material=inst["lineage"]["material"], value_text="2.84", unit="W/(m K)",
        ),
    ]
    secs = build_sections_offline(pages, claims)
    assert [s["title"] for s in secs] == ["Results", "Methods"]
    assert secs[0]["recommended_code"] is None
    assert secs[0]["attribution_status"] == "unattributed"
    assert secs[1]["recommended_code"] == "kaldo"
    assert secs[1]["attribution_status"] == "attributed"
    assert {"kaldo", "phono3py", "shengbte", "almabte", "gpumd"} <= {
        c["id"] for c in secs[1]["compatible_codes"]
    }
    assert all(c["id"] != "kaldo" for c in secs[1]["alternative_codes"])


def test_offline_golden_public_zenodo_6671639_gpumd():
    """Traceable open-access CC-BY-4.0 Zenodo validation fixture:
    Wang, Fan, Qian, and Caro, doi:10.5281/zenodo.6671639 (Zenodo record
    6671638, supplement to arXiv:2206.07605, CC-BY-4.0). Uses verbatim Zenodo
    record text and arXiv abstract."""
    from omai.paper_parser import build_sections_offline, validate

    # Verbatim text from https://zenodo.org/api/records/6671638 (CC-BY-4.0)
    # and https://arxiv.org/abs/2206.07605.
    pages = [
        (
            "Abstract\n"
            "Using both the heterogeneous and the homogeneous nonequilibrium MD methods and the "
            "related spectral decomposition techniques, we calculate the temperature- and "
            "thickness-dependent thermal conductivity values of a-Si and show that they agree "
            "well with available experimental results from 10 K to room temperature.\n"
        ),
        (
            "1. Dataset Provenance\n"
            "This is the data set for the preprint arXiv:2206.07605 [cond-mat.mtrl-sci], "
            "obtained by the GPUMD code.\n"
            "1). NEMD directory contains calculations of ballistic conductance using NEMD method, "
            "where 6 independent cycles are run to average.\n"
        ),
    ]
    abs_quote = (
        "we calculate the temperature- and thickness-dependent thermal conductivity values of a-Si"
    )
    zen_quote = (
        "This is the data set for the preprint arXiv:2206.07605 [cond-mat.mtrl-sci], "
        "obtained by the GPUMD code."
    )
    assert validate.quote_verified(abs_quote, pages[0])
    assert validate.quote_verified(zen_quote, pages[1])

    claims = [
        _eligible_claim(
            0, "ThermalConductivity[transport_model=hnemd]", abs_quote, [1],
            material="a-Si", value_text="1.5", unit="W/(m K)",
        ),
        _eligible_claim(
            1, "ThermalConductivity[transport_model=nemd]", zen_quote, [2],
            material="a-Si", value_text="1.5", unit="W/(m K)",
        ),
    ]
    secs = build_sections_offline(pages, claims)
    assert [s["title"] for s in secs] == ["Abstract", "1. Dataset Provenance"]
    # Abstract names no simulation code -> stays cleanly unattributed.
    assert secs[0]["recommended_code"] is None
    assert secs[0]["attribution_status"] == "unattributed"
    assert {"gpumd", "kaldo", "phono3py"} <= {c["id"] for c in secs[0]["compatible_codes"]}
    # Dataset provenance section affirmatively states "obtained by the GPUMD code" -> gpumd.
    assert secs[1]["recommended_code"] == "gpumd"
    assert secs[1]["attribution_status"] == "attributed"
    assert all(c["id"] != "gpumd" for c in secs[1]["alternative_codes"])
    assert len(secs[1]["subgraph"]["nodes"]) <= 8
    assert secs[1]["subgraph"]["edges"]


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
