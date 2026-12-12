"""Drift guards for README.md, technical specs, briefs, and openmaterials.tex.

Prevents the headline counts in README.md and flagship documentation from
falling behind docs/data/*.json (for example, README saying 33 codes when
codes.json holds 50).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from omai.formula_bindings import verify_source_references
from omai.map_data import DOMAINS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data"


def _load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_readme_counts_match_published_data():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    graph = _load("graph.json")
    codes = _load("codes.json")
    instances = _load("instances.json")
    roadmap = _load("lean_roadmap.json")
    lean = _load("lean.json")
    bindings = _load("formula_bindings.json")
    plots = _load("plot_bindings.json")

    n_codes = len(codes)
    n_nodes = len(graph["nodes"])
    n_links = len(graph["links"])
    n_ops = len(roadmap["rows"])
    n_tiers = len(graph["tiers"])
    n_values = len(instances)
    n_lean_nodes = len(lean["nodes"])
    n_proved = bindings["coverage"]["operators_proved"]
    n_plots = len(plots["plots"])

    assert f"**{n_codes} codes**" in readme, f"README must state {n_codes} codes"
    assert f"| Code representations | **{n_codes}** codes and workflows |" in readme
    assert f"**{n_nodes} quantities**" in readme
    assert f"| Typed quantities | **{n_nodes}** (" in readme
    assert f"| Directed links | **{n_links}** (" in readme
    assert f"| Symbolic operators | **{n_ops}** across **{n_tiers}** tiers |" in readme
    assert f"**{n_values} sourced values**" in readme
    assert f"| Committed values | **{n_values}** (" in readme
    assert f"**{n_lean_nodes}** node dimensions, **{n_proved}** proven operator theorems" in readme
    assert f"| Bound plots | **{n_plots}** standard literature plots |" in readme
    assert f"<{len(DOMAINS)} domain pkgs>/" in readme


def test_readme_install_line_and_no_stale_drift():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    first_15 = "\n".join(readme.splitlines()[:15])
    assert "pip install openmaterials-ai" in first_15, "pip install must appear in the first 15 lines"
    for stale in ("33 codes", "33 representations", "docs/deck", "Map tab"):
        assert stale not in readme, f"stale text {stale!r} found in README.md"
    for spec_rel in re.findall(r"\((docs/specs/[^)]+\.md)\)", readme):
        assert (ROOT / spec_rel).is_file(), f"missing linked spec {spec_rel}"


def test_openmaterials_brief_and_tex_have_no_stale_counts():
    codes = _load("codes.json")
    brief = _load("briefs/openmaterials-ai.json")
    detail_text = " ".join(d["text"] for d in brief["detail"])
    assert f"{len(codes)} codes" in detail_text
    assert "33 codes" not in detail_text
    assert "4.31.0" not in detail_text
    assert "4.35.0" in detail_text

    tex = (ROOT / "docs" / "openmaterials.tex").read_text(encoding="utf-8")
    for stale in ("33 ingested representations", "33 representations", "GPUMD 14"):
        assert stale not in tex, f"stale text {stale!r} still present in docs/openmaterials.tex"


def test_verify_source_references_missing_physlib_gives_friendly_error(tmp_path):
    missing = tmp_path / "does-not-exist"
    with pytest.raises(FileNotFoundError, match=r"lean/bridge/check\.sh"):
        verify_source_references({"upstream": {"revision": "0" * 40}, "bindings": []}, missing)
