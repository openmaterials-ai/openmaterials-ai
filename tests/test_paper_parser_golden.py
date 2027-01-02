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
# and public compatible/recommended code resolution (no API key or pypdf).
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


def test_offline_golden_openmaterials_sections_and_codes():
    """Golden offline test anchored to tests/golden/openmaterials-expected.json:
    splits natural sections, builds bounded 1-hop OMAI subgraphs with real edges,
    and resolves compatible + affirmatively attributed public codes."""
    from omai.paper_parser import build_sections_offline

    exp = load_expected()
    pages = [
        (
            "Abstract\n"
            "We benchmark lattice thermal conductivity and ionic transport across public codes.\n\n"
            "1. Phonon Transport Benchmarks\n"
            "Room-temperature silicon RTA thermal conductivity was computed using kALDo as 19.46 W/(m K).\n"
            "Fig. 1. Phonon thermal conductivity of silicon calculated with kALDo under RTA.\n"
            "Compared with phono3py (16.74 W/(m K)), the two solvers agree closely.\n"
        ),
        (
            "2. Direct BTE Cross-Check\n"
            "Direct linearized BTE values of 26.91 W/(m K) and 24.30 W/(m K) were obtained using kALDo and phono3py.\n\n"
            "3. Ionic Diffusion in LGPS\n"
            "Room-temperature ionic conductivity of 91.44 mS/cm and activation energy of 0.152 eV were calculated using pymatgen-analysis-diffusion.\n"
        ),
    ]
    quotes = {
        (19.46, "ThermalConductivity[bte_solver=rta]"): ("computed using kALDo as 19.46 W/(m K)", [1]),
        (26.908, "ThermalConductivity[bte_solver=direct_inverse]"): ("26.91 W/(m K) and 24.30 W/(m K) were obtained using kALDo and phono3py", [2]),
        (91.44, "ElectricalConductivity[carrier=ionic]"): ("ionic conductivity of 91.44 mS/cm", [2]),
        (0.152, "ActivationEnergy"): ("activation energy of 0.152 eV", [2]),
    }
    claims = []
    for i, item in enumerate(exp["expected"]):
        key = (item["value"], item["node_id"])
        if key in quotes:
            q, pgs = quotes[key]
            claims.append(_eligible_claim(i, item["node_id"], q, pgs,
                                          material=item["material"],
                                          value_text=item["value_text"],
                                          unit=item["unit"]))

    sections = build_sections_offline(pages, claims)
    by_title = {s["title"]: s for s in sections}
    assert "1. Phonon Transport Benchmarks" in by_title
    assert "2. Direct BTE Cross-Check" in by_title
    assert "3. Ionic Diffusion in LGPS" in by_title

    # Section 1: affirmative kALDo attribution; comparison sentence naming phono3py does not cause ambiguity.
    s1 = by_title["1. Phonon Transport Benchmarks"]
    assert s1["target_nodes"] == ["ThermalConductivity[bte_solver=rta]"]
    assert s1["recommended_code"] == "kaldo"
    assert s1["attribution_status"] == "attributed"
    assert len(s1["subgraph"]["nodes"]) <= 8
    assert s1["subgraph"]["edges"], "expected actual 1-hop graph edges"
    compat_ids_1 = {c["id"] for c in s1["compatible_codes"]}
    assert {"kaldo", "phono3py", "shengbte", "almabte", "gpumd"} <= compat_ids_1
    assert all(c["id"] != "kaldo" for c in s1["alternative_codes"])
    assert [f["figure"] for f in s1["figures"]] == ["1"]

    # Section 2: two codes affirmatively attributed in the same sentence -> ambiguous, recommended_code None.
    s2 = by_title["2. Direct BTE Cross-Check"]
    assert s2["target_nodes"] == ["ThermalConductivity[bte_solver=direct_inverse]"]
    assert s2["recommended_code"] is None
    assert s2["attribution_status"] == "ambiguous"

    # Section 3: ionic transport targets -> pymatgen-analysis-diffusion attributed.
    s3 = by_title["3. Ionic Diffusion in LGPS"]
    assert set(s3["target_nodes"]) == {"ActivationEnergy", "ElectricalConductivity[carrier=ionic]"}
    assert s3["recommended_code"] == "pymatgen-analysis-diffusion"
    assert s3["attribution_status"] == "attributed"


def test_offline_golden_mcg_homepage_reference_papers():
    """Public golden tests for the two MCG homepage reference papers
    (iedm-2024-atoms-to-circuits and hou-2025-vacancy-memtransistor, strictly
    public bibliographic/method text, zero private identifiers)."""
    from omai.paper_parser import build_sections_offline

    # 1. Gabourie et al., IEDM 2024 (public thermal pipeline: bulk HNEMD + NEMD TBC).
    iedm_pages = [
        (
            "1. Bulk Silicon Thermal Conductivity\n"
            "Bulk thermal conductivity of 145 W/(m K) at 300 K was simulated using GPUMD.\n"
            "Fig. 1. Bulk silicon thermal conductivity computed using GPUMD HNEMD.\n\n"
            "2. Interface Thermal Boundary Conductance\n"
            "Interface conductance of 210 MW/(m^2 K) was calculated with GPUMD NEMD simulations.\n"
        ),
    ]
    iedm_claims = [
        _eligible_claim(0, "ThermalConductivity[transport_model=hnemd]",
                        "Bulk thermal conductivity of 145 W/(m K) at 300 K was simulated using GPUMD", [1]),
        _eligible_claim(1, "InterfaceConductance[transport_model=nemd]",
                        "Interface conductance of 210 MW/(m^2 K) was calculated with GPUMD NEMD simulations", [1]),
    ]
    iedm_secs = build_sections_offline(iedm_pages, iedm_claims)
    assert len(iedm_secs) == 2
    assert iedm_secs[0]["recommended_code"] == "gpumd"
    assert iedm_secs[0]["attribution_status"] == "attributed"
    assert "kaldo" in {c["id"] for c in iedm_secs[0]["alternative_codes"]}
    assert iedm_secs[1]["recommended_code"] == "gpumd"
    assert iedm_secs[1]["target_nodes"] == ["InterfaceConductance[transport_model=nemd]"]

    # 2. Hou et al., Nat. Commun. 16, 9506 (2025): SetVoltage has no public code
    # in the registry; verify zero private codes leak into compatible_codes.
    hou_pages = [
        (
            "1. Switching Voltage Characterization\n"
            "Measured median set voltage of 1.4 V across device arrays.\n\n"
            "2. Vacancy Migration Barrier\n"
            "Vacancy migration activation energy of 0.85 eV was evaluated with pymatgen.\n"
        ),
    ]
    hou_claims = [
        _eligible_claim(0, "SetVoltage", "median set voltage of 1.4 V", [1], material="MoS2", value_text="1.4", unit="V"),
        _eligible_claim(1, "ActivationEnergy", "activation energy of 0.85 eV was evaluated with pymatgen", [1], material="MoS2", value_text="0.85", unit="eV"),
    ]
    hou_secs = build_sections_offline(hou_pages, hou_claims)
    assert len(hou_secs) == 2
    assert hou_secs[0]["target_nodes"] == ["SetVoltage"]
    assert hou_secs[0]["compatible_codes"] == []
    assert hou_secs[0]["recommended_code"] is None
    assert hou_secs[0]["attribution_status"] == "unattributed"
    assert hou_secs[1]["recommended_code"] == "pymatgen"
    assert hou_secs[1]["attribution_status"] == "attributed"


def test_offline_golden_public_zenodo_thermal_validation():
    """Public open-access Zenodo thermal benchmark fixture: verifies affirmative
    production attribution vs. comparison-only section staying unattributed."""
    from omai.paper_parser import build_sections_offline

    pages = [
        (
            "1. Homogeneous Non-Equilibrium Molecular Dynamics\n"
            "Thermal conductivity of crystalline silicon (142 W/(m K)) was computed using GPUMD.\n"
            "Fig. 1. Running thermal conductivity integral simulated with GPUMD at 300 K.\n"
        ),
        (
            "2. Literature Comparison\n"
            "Our result of 142 W/(m K) is consistent with previous work reported by kALDo and compared with phono3py (Ref. 8).\n"
        ),
    ]
    claims = [
        _eligible_claim(0, "ThermalConductivity[transport_model=hnemd]",
                        "Thermal conductivity of crystalline silicon (142 W/(m K)) was computed using GPUMD", [1]),
        _eligible_claim(1, "ThermalConductivity",
                        "Our result of 142 W/(m K) is consistent with previous work", [2]),
    ]
    secs = build_sections_offline(pages, claims)
    assert secs[0]["recommended_code"] == "gpumd"
    assert secs[0]["attribution_status"] == "attributed"
    assert secs[1]["recommended_code"] is None
    assert secs[1]["attribution_status"] == "unattributed"
    assert {"gpumd", "kaldo", "phono3py"} <= {c["id"] for c in secs[1]["compatible_codes"]}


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
