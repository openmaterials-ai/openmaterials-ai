"""Regression tests for Playground (/play/) and Learn (/learn/) repairs (PR 3).

Covers:
- #id= and #s= race condition fix (lineageHashHasRecord + renderInstanceEmpty)
- Learn tab sub-map rendering, dict conditions formatting, dropzone-first layout,
  Esfarjani 2011 example button, Anthropic prompt caching, SHORTLINK_ORIGIN
- LearnLib.buildInstance alignment with committed docs/data/instances/*.json schema
  and cross-language lineage_id parity with Python omai.lineages
- Distance tab full-width mode, Share hash persistence, and deduplicated instances fetch
- Datasheet node/code links, MCG disclosure copy, ?src=omai-play, and MCG_COMPUTABLE
  alignment with docs/data/graph.json
- Reserved caption band (non-overlapping) and single-row scrollable mobile tabs
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from omai import lineages as lin

_REPO = Path(__file__).resolve().parents[1]
_DOCS = _REPO / "docs"
_PLAY = _DOCS / "play" / "index.html"
_DIST_TAB = _DOCS / "play" / "distance-tab.js"
_LEARN_LIB = _DOCS / "learn" / "lib.js"
_GRAPH = json.loads((_DOCS / "data" / "graph.json").read_text())


def _grab_function(html: str, name: str) -> str:
    m = re.search(r"(?:async )?function %s\s*\([^)]*\)\s*\{" % re.escape(name), html)
    assert m, f"could not find function {name}"
    i, depth = m.end(), 1
    while i < len(html) and depth:
        c = html[i]
        depth += c == "{"
        depth -= c == "}"
        i += 1
    return html[m.start():i]


def test_lineage_hash_recognizes_x_id_and_s_and_empty_sets_rendered():
    html = _PLAY.read_text()
    empty_fn = _grab_function(html, "renderInstanceEmpty")
    err_fn = _grab_function(html, "showLineageError")
    assert "lineageHasRendered = true;" in empty_fn
    assert "lineageHasRendered = true;" in err_fn

    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    fn = _grab_function(html, "lineageHashHasRecord")
    script = fn + """
const cases = [
  ['#id=0000000000000000000000000000000000000000000000000000000000000000', true],
  ['#/play?tab=lineage&id=f735a05c14db', true],
  ['#s=2kPq7xYzA', true],
  ['#/play?tab=lineage&x=gabc', true],
  ['#/play?tab=lineage', false],
  ['#tab=learn', false],
  ['', false],
];
for (const [h, want] of cases) {
  global.location = { hash: h };
  const got = lineageHashHasRecord();
  if (got !== want) { console.error(h, got, want); process.exit(1); }
}
console.log('ok');
"""
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_learn_tab_repairs_dropzone_first_example_submap_and_caching():
    html = _PLAY.read_text()
    learn_panel = html.split('data-panel="learn"', 1)[1].split('data-panel="', 1)[0]
    assert learn_panel.index('id="dropzone"') < learn_panel.index("How your PDF is handled"), \
        "PDF dropzone must appear above the privacy disclosure"
    assert "<details" in learn_panel and "<summary>How your PDF is handled</summary>" in learn_panel
    assert 'id="tryExamplePaper"' in learn_panel
    assert "Esfarjani 2011 (Si)" in learn_panel
    assert "instantly" not in learn_panel
    assert "../learn/demo/esfarjani-si.json" in html

    # renderResult draws sub-map and formats conditions via LearnLib.formatConditions
    render_res = _grab_function(html, "renderResult")
    assert "renderSubmap(" in render_res, "renderResult must draw the paper sub-map"
    assert "LearnLib.formatConditions(" in render_res, "conditions must format objects safely"
    assert "escHtml(" not in html, "duplicated escHtml helper must be removed"
    assert "lnTex(" not in html, "duplicated lnTex helper must be removed"

    # Prompt caching enabled on the catalog system prompt block
    extract_fn = _grab_function(html, "extractWithLLM")
    assert "cache_control" in extract_fn and "ephemeral" in extract_fn

    # SHORTLINK_ORIGIN migrated off personal workers.dev staging host
    assert "openmaterials-site.giuseppe-barbalinardo.workers.dev" not in html
    assert "shortlinkOrigin: 'https://openmaterials.ai'" in html


def test_caption_is_a_reserved_band_above_the_stage():
    html = _PLAY.read_text()
    canvas = html.split('<div class="pg-canvas canvas">', 1)[1].split('<div id="linStage"', 1)[0]
    assert canvas.index('id="pgCaption"') < canvas.index('class="pg-stage"') < canvas.index('id="pgsvg"'), \
        "#pgCaption must sit in a reserved band above .pg-stage/#pgsvg"
    assert ".pg-caption{position:absolute" not in html


def test_distance_tab_full_width_share_and_single_instances_fetch():
    html = _PLAY.read_text()
    dist_js = _DIST_TAB.read_text()
    assert "pg-full-left" in html
    assert "body.pg-full-left .pg-canvas{display:none;}" in html
    assert "body.pg-full-left .pg-left{max-height:none;" in html
    assert html.count("fetch('../data/instances.json')") == 1, \
        "instances.json must be fetched once via loadPlayInstances()"
    assert "fetch('../data/instances.json')" not in dist_js
    assert "deps.loadPlayInstances()" in dist_js
    assert "PlayDistance.getShareParams()" in html
    assert "'&fa='" in html and "'&fb='" in html


def test_datasheet_links_mcg_disclosure_and_computable_nodes():
    html = _PLAY.read_text()
    ds = _grab_function(html, "datasheetHTML")
    rep = _grab_function(html, "reproduceHTML")
    assert '../map/#node=\' + encodeURIComponent(node)' in ds, "node id must link to /map/#node=..."
    assert '../codes/\' + encodeURIComponent(c.code) + \'/' in rep, "codes must link to /codes/<slug>/"
    assert "upstream</a>" in rep
    assert "permanent record" not in html.lower()
    assert "a paid service from Da Vinci Labs (which also builds this site)" in rep
    assert "SHA-256 record of its input and output files after it." in rep
    assert "https://materialscodegraph.com/?src=omai-play#hero-connect" in rep
    assert "kind !== 'measurement'" in rep

    # Verify every key in MCG_COMPUTABLE is a real base node in docs/data/graph.json
    m = re.search(r"var MCG_COMPUTABLE\s*=\s*\{(.*?)\};", html, re.S)
    assert m, "MCG_COMPUTABLE not found"
    keys = re.findall(r"'([^']+)'\s*:\s*1", m.group(1))
    base_nodes = {n["id"].split("[")[0] for n in _GRAPH["nodes"]}
    unknown = sorted(set(keys) - base_nodes)
    assert not unknown, f"MCG_COMPUTABLE contains non-existent graph nodes: {unknown}"
    for expected in ("ThermalConductivity", "BulkModulus", "ElasticConstants",
                     "Frequency", "Diffusivity", "SurfaceEnergy",
                     "AdsorptionEnergy", "FormationEnergy"):
        assert expected in keys, f"{expected} missing from MCG_COMPUTABLE"


def test_learnlib_build_instance_matches_python_lineage_id_and_validator():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    script = """
const L = require(%s);
const out = [
  L.buildInstance(
    { node_id: 'ThermalConductivity[bte_solver=rta]', material: 'Si',
      conditions: '277 K', value: 166, units: 'W/m/K', uncertainty: null,
      quote: 'extrapolated value to be 166 W/mK', page: 8 },
    { title: 'Heat transport in silicon', ref: 'paper:esfarjani-2011' }
  ),
  L.buildInstance(
    { node_id: 'ActivationEnergy', material: 'LGPS',
      conditions: { T_range: '600-1000K', potential: 'MatPES-r2SCAN' },
      value: 0.152, units: 'eV', uncertainty: 0.035,
      quote: 'Ea = 0.152 eV', page: 3, kind: 'simulation' },
    { title: 'Diffusion in LGPS', ref: 'doi:10.1234/example' }
  )
];
console.log(JSON.stringify(out));
""" % json.dumps(str(_LEARN_LIB))
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    recs = json.loads(proc.stdout)
    name_to_uid = {n["id"]: n["uid"] for n in _GRAPH["nodes"]}
    for rec in recs:
        assert set(rec.keys()) == {"id", "kind", "lineage", "source"}
        assert not rec["source"]["ref"].startswith("paper:paper:")
        assert rec["id"] == lin.lineage_id(rec["lineage"])
        lin.validate_light(rec, name_to_uid=name_to_uid)
