"""Per-instance value pages make a hash permalink unfurl and give the value a page.

The playground datasheet at /play/#id=<hash> is client-side (GitHub Pages), so a
crawler that pastes the link into Slack or a social card never runs the JS and
the permalink unfurls to nothing. The build emits one static page per committed
value at docs/i/<id>/index.html: the OG metadata a crawler reads, the value and
its fields, and an ordinary link into the SAME #id= resolver the playground
already speaks. The sitemap lists every one of them.

These pin the stub the way test_play_envelope_decode.py pins the resolver: the
build's real output (build_share_stubs / write_share_stubs) against the committed
instances. The datasheet's one Copy link hands out the /l/ short link; the stubs
stay the crawlable front door to the same #id= resolver.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import pytest

import omai.map_data as map_data
from omai.map_data import (
    SITEMAP_PATHS,
    _card_number,
    build_instances,
    build_share_stubs,
    build_sitemap,
    write_share_stubs,
    write_sitemap,
)

_REPO = Path(__file__).resolve().parents[1]
_PLAY = _REPO / "docs" / "play" / "index.html"
_SHARE_DIR = _REPO / "docs" / "i"
_TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]*)">')
_DATASHEET_RE = re.compile(r'<p><a href="(/play/#id=[0-9a-f]{64})">Open the datasheet</a></p>')
_HOSTILE = {
    "id": "a" * 64, "variable": "BandGap",
    "material": 'A & B "x" <y>', "conditions": {"note<": 'q"&'},
    "value": 1.1, "units": "eV", "uncertainty": None,
    "source": {"kind": "simulation", "ref": "code&<>"},
    "node_uid": "z" * 64,
}


# --------------------------------------------------------------------------
# The build emits one stub per committed value, and only those.
# --------------------------------------------------------------------------

def test_every_instance_has_a_stub_titled_with_its_material():
    """Every committed value gets a stub whose og:title names its property and
    material (the customer-facing pair), so a shared /i/<id>/ link unfurls with
    what it opens. The datasheet link is that value's own #id= permalink."""
    insts = build_instances()
    assert insts, "no instances projected"
    stubs = build_share_stubs(insts)
    assert set(stubs) == {e["id"] for e in insts}, \
        "the stub set must be exactly the instance set"
    for e in insts:
        page = stubs[e["id"]]
        mat = e.get("material")
        mat_name = mat.get("name") if isinstance(mat, dict) else mat
        title = _TITLE_RE.search(page)
        assert title, f"{e['id'][:12]}: no og:title in the stub"
        if mat_name:
            assert str(mat_name) in title.group(1), \
                f"{e['id'][:12]}: og:title omits the material {mat_name!r}"
        assert title.group(1).endswith(" | OpenMaterials"), title.group(1)
        assert f"<title>{title.group(1)}</title>" in page, \
            f"{e['id'][:12]}: <title> and og:title differ"
        # the datasheet link is THIS value's id, into the #id= resolver
        link = _DATASHEET_RE.search(page)
        assert link and link.group(1) == f"/play/#id={e['id']}", \
            f"{e['id'][:12]}: datasheet link does not match its id"


def test_stub_carries_the_unfurl_metadata_and_stays_put():
    """Each page is the crawler surface AND the reader's page: og:site_name, the
    site's share image as a large card, a canonical link, the site sheet, a
    heading, and an ordinary datasheet link. No refresh and no script, so the
    page does not move a reader away."""
    stubs = build_share_stubs()
    for page in stubs.values():
        assert 'http-equiv="refresh"' not in page and "<script" not in page
        assert "<noscript" not in page and "location." not in page
    page = next(iter(stubs.values()))
    for needle in (
        '<meta property="og:site_name" content="openmaterials.ai">',
        '<meta property="og:image" content="https://openmaterials.ai/assets/og.png">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="',
        '<meta name="twitter:card" content="summary_large_image">',
        '<link rel="canonical"',
        '<link rel="stylesheet" href="/assets/site.css">',
        "<h1>",
        "<dl>\n<dt>Property</dt>",
        '<meta name="description" content="',
        ">Open the datasheet</a></p>",
    ):
        assert needle in page, f"a stub is missing {needle!r}"


def test_value_and_provenance_ride_in_the_description():
    """The og:description states the value (six significant digits, as the
    datasheet prints it, with the uncertainty when one is committed) and
    units, the record's kind and its source ref, and a visible paragraph
    repeats it for a client that runs no JS."""
    insts = build_instances()
    stubs = build_share_stubs(insts)
    for e in insts:
        page = stubs[e["id"]]
        m = re.search(r'<meta property="og:description" content="([^"]*)">', page)
        assert m, f"{e['id'][:12]}: no og:description"
        unc = e.get("uncertainty")
        value = _card_number(e["value"]) + (
            f" \u00b1 {_card_number(unc)}" if unc is not None else "")
        said = (f"{value} {e['units']} "
                f"({e['source']['kind']}, source {e['source']['ref']})")
        assert html.unescape(m.group(1)) == (
            f"{said} is a committed value on the OpenMaterials map."), m.group(1)
        p = re.search(r"^<p>([^<]*)</p>$", page, re.M)
        assert p and html.unescape(p.group(1)).endswith(f": {said}."), \
            f"{e['id'][:12]}: no visible value paragraph"


def test_every_interpolated_field_is_html_escaped():
    """A material, condition or ref carrying &, <, >, or a quote is escaped,
    never injected raw into the page (the same real-values bar the projection
    holds), in the heading and the field list alike."""
    page = build_share_stubs([_HOSTILE])["a" * 64]
    assert "A & B" not in page and 'B "x"' not in page, "a special char leaked raw"
    for entity in ("&amp;", "&quot;", "&lt;", "&gt;"):
        assert entity in page, f"expected {entity} in the escaped stub"
    assert "<h1>Band gap of A &amp; B &quot;x&quot; &lt;y&gt;</h1>" in page
    assert "<dt>Material</dt><dd>A &amp; B &quot;x&quot; &lt;y&gt;</dd>" in page
    assert "<dt>Conditions</dt><dd>note&lt; = q&quot;&amp;</dd>" in page
    assert "<dt>Source</dt><dd>simulation, code&amp;&lt;&gt;</dd>" in page
    desc = ("1.1 eV (simulation, source code&amp;&lt;&gt;) is a committed value "
            "on the OpenMaterials map.")
    assert f'<meta name="description" content="{desc}">' in page
    assert f'<meta property="og:description" content="{desc}">' in page


def test_the_field_list_states_the_committed_record():
    """Each page lists, in order, the node linked to its place on /map/, the
    material, the value with its units, the source as kind and ref, the
    conditions in the record's order under one label, and the record id."""
    insts = build_instances()
    stubs = build_share_stubs(insts)
    for e in insts:
        page = stubs[e["id"]]
        dl = page[page.index("<dl>\n"):page.index("</dl>\n")]
        labels = re.findall(r"<dt>([^<]*)</dt>", dl)
        expected = ["Property", "Material", "Value", "Source", "Conditions", "Record"]
        assert labels == [x for x in expected if x != "Conditions" or e["conditions"]]
        href = "/map/#node=" + quote(e["variable"], safe="")
        base = re.sub(r"\[.*$", "", e["variable"])
        assert f'<dt>Property</dt><dd><a href="{html.escape(href)}">' \
               f'{html.escape(base)}</a></dd>' in dl, e["id"][:12]
        assert f"<dt>Value</dt><dd>{html.escape(_card_number(e['value']))}" in dl
        assert f"{html.escape(e['units'])}</dd>" in dl
        assert (f"<dt>Source</dt><dd>{e['source']['kind']}, "
                f"{html.escape(e['source']['ref'])}</dd>") in dl
        keys = [html.unescape(m) for m in re.findall(r"<dd>([^<=]*) = ", dl)]
        assert keys == list(e["conditions"]), e["id"][:12]
        assert f"<dt>Record</dt><dd><code>{e['id']}</code></dd>" in dl
        assert "None" not in dl and "null" not in dl


def test_an_empty_field_leaves_its_row_out():
    """A bare record prints only its id. Neither None nor null reaches the page."""
    page = build_share_stubs([{"id": "b" * 64, "source": {}, "conditions": {"x": None}}])
    page = page["b" * 64]
    dl = page[page.index("<dl>\n"):page.index("</dl>\n")]
    assert dl == f"<dl>\n<dt>Record</dt><dd><code>{'b' * 64}</code></dd>\n"
    assert "None" not in page and "null" not in page
    only_kind = build_share_stubs([{**_HOSTILE, "source": {"kind": "measurement"}}])
    assert "<dt>Source</dt><dd>measurement</dd>" in only_kind["a" * 64]


def test_the_map_reads_the_node_anchor_the_page_writes():
    """The property link opens /map/#node=<id>: the map selects the node named
    by the node parameter of its hash, keyed by the node id."""
    page = (_REPO / "docs" / "map" / "index.html").read_text()
    assert "function nodeFromHash(){ return new URLSearchParams(location.hash.slice(1))" \
           ".get('node'); }" in page
    assert "nodeById[n.id]=n" in page
    node_ids = {n["id"] for n in json.loads((_REPO / "docs" / "data" / "graph.json")
                                          .read_text())["nodes"]}
    assert {e["variable"] for e in build_instances()} <= node_ids
    href = re.search(r'<dt>Property</dt><dd><a href="([^"]*)">',
                     build_share_stubs([{**_HOSTILE, "variable": "A[b=c d]"}])["a" * 64])
    assert parse_qs(urlsplit(href.group(1)).fragment) == {"node": ["A[b=c d]"]}


def test_the_fixed_paragraphs_appear_once_on_every_page():
    """After the field list: the committed paragraph, the datasheet link, then
    the MaterialsCodeGraph paragraph that opens with its link, each once."""
    text = map_data.VALUE_PAGE_TEXT
    committed = f'<p class="value-note">{text["committed"]}</p>\n'
    mcg = ('<p><a href="https://materialscodegraph.com/?ref=omai-value#hero-connect">'
           'MaterialsCodeGraph</a>, from Da Vinci Labs, runs simulation codes for AI agents '
           'over MCP, with a binding token quote before every run and a permanent record '
           'after it.</p>\n')
    assert text["committed"] == (
        "This value is committed to the OpenMaterials map, a versioned map of physical "
        "quantities and the formulas that connect them. The record names its source and "
        "conditions. Map data is licensed CC BY 4.0.")
    for rid, page in build_share_stubs().items():
        tail = (f"</dl>\n{committed}<p><a href=\"/play/#id={rid}\">Open the datasheet</a></p>\n"
                f"{mcg}</main>\n</body>\n</html>\n")
        assert page.endswith(tail), rid[:12]
        assert page.count(text["committed"]) == 1 and page.count("MaterialsCodeGraph") == 1
        assert page.count("materialscodegraph.com") == 1


def test_a_hostile_name_stays_escaped_in_the_heading_and_the_description():
    """The name reaches the h1, and the value and source reach the meta
    description. Markup in either is escaped, never live."""
    hostile = {**_HOSTILE, "material": '<script>"x" & \'y\'',
               "source": {"kind": "simulation", "ref": '"><script>'}}
    page = build_share_stubs([hostile])["a" * 64]
    assert "<script>" not in page
    assert "<h1>Band gap of &lt;script&gt;&quot;x&quot; &amp; &#x27;y&#x27;</h1>" in page
    assert ('<meta name="description" content="1.1 eV (simulation, source '
            '&quot;&gt;&lt;script&gt;) is a committed value on the OpenMaterials map.">'
            ) in page


# --------------------------------------------------------------------------
# Determinism, and the tree matches the projection exactly (no orphans).
# --------------------------------------------------------------------------

def test_regeneration_is_deterministic():
    assert build_share_stubs() == build_share_stubs(), \
        "two builds of the stubs must be byte-identical"


def test_write_share_stubs_matches_the_instance_set_and_prunes_orphans(tmp_path):
    """Written to disk, the stub tree is EXACTLY the instance set: every value has
    docs/i/<id>/index.html, and a stale stub from a prior build is pruned so no
    orphan permalink is served."""
    out = tmp_path / "i"
    orphan = out / ("d" * 64)
    orphan.mkdir(parents=True)
    (orphan / "index.html").write_text("stale")
    write_share_stubs(out)
    ids = {e["id"] for e in build_instances()}
    on_disk = {p.name for p in out.iterdir() if p.is_dir()}
    assert on_disk == ids, "the served stub set must equal the instance set"
    assert not orphan.exists(), "a stale stub must be pruned"
    for rid in ids:
        assert (out / rid / "index.html").is_file(), f"{rid[:12]}: no index.html"


def test_the_committed_stub_tree_is_up_to_date():
    """The docs/i tree checked into the build is not stale: it is exactly what the
    current projection produces, so a reviewer never merges a stale permalink."""
    if not _SHARE_DIR.exists():
        pytest.skip("docs/i not generated in this checkout; build emits it")
    expected = build_share_stubs()
    on_disk = {p.name for p in _SHARE_DIR.iterdir()
               if p.is_dir() and re.fullmatch(r"[0-9a-f]{64}", p.name)}
    assert on_disk == set(expected), "docs/i is stale; rerun python -m omai.map_data"
    for rid, doc in expected.items():
        assert (_SHARE_DIR / rid / "index.html").read_text() == doc, \
            f"{rid[:12]}: committed stub differs from the build output"


# --------------------------------------------------------------------------
# The sitemap lists the hand-listed pages, then every value page.
# --------------------------------------------------------------------------

def test_the_sitemap_keeps_the_listed_pages_and_adds_each_value(tmp_path):
    """The 64 hand-listed URLs come first in their order, then one /i/<id>/ per
    committed value in sorted order, and the committed sitemap is the build's."""
    built = build_sitemap()
    assert (_REPO / "docs" / "sitemap.xml").read_text() == built, \
        "docs/sitemap.xml is stale. Rerun python -m omai.map_data"
    locs = re.findall(r"<loc>([^<]+)</loc>", built)
    assert len(SITEMAP_PATHS) == 64 and len(set(SITEMAP_PATHS)) == 64
    assert locs[:64] == [f"https://openmaterials.ai/{p}" for p in SITEMAP_PATHS]
    ids = sorted(e["id"] for e in build_instances())
    assert locs[64:] == [f"https://openmaterials.ai/i/{rid}/" for rid in ids]
    fewer = build_sitemap([{"id": rid} for rid in ids[1:]])
    assert f"/i/{ids[0]}/" not in fewer and fewer.count("<loc>") == 64 + len(ids) - 1
    assert write_sitemap(tmp_path / "sitemap.xml").read_text() == built


# --------------------------------------------------------------------------
# #id= stays the resolver the page links into.
# --------------------------------------------------------------------------

def test_id_fragment_remains_the_resolver():
    """A page's link into /play/#id=<id> opens the datasheet: the page still
    routes #id=<hash> through the resolver."""
    html = _PLAY.read_text()
    assert "function resolveInstanceById" in html
    assert "id=([0-9a-fA-F]+)" in html, "the #id= router is gone"


def test_titles_name_the_value_and_tell_different_values_apart():
    """The title and og:title read "{name}: {value} | OpenMaterials", so two
    committed records with a different name or value get different titles. Two
    records with one name and one value, from two sources, may share a title.
    A value with no number keeps the name alone."""
    stubs = build_share_stubs()
    pairs_by_title: dict[str, set] = {}
    for page in stubs.values():
        name = re.search(r"<h1>([^<]*)</h1>", page).group(1)
        value = re.search(r"<dt>Value</dt><dd>([^<]*)</dd>", page)
        pair = (name, value.group(1) if value else None)
        pairs_by_title.setdefault(_TITLE_RE.search(page).group(1), set()).add(pair)
    assert all(len(pairs) == 1 for pairs in pairs_by_title.values())
    shared = len(stubs) - len(pairs_by_title)
    print(f"{len(stubs)} value pages, {shared} share a title with another")
    page = build_share_stubs([_HOSTILE])["a" * 64]
    assert "<title>Band gap of " in page and ": 1.1 eV | OpenMaterials</title>" in page
    bare = build_share_stubs([{"id": "b" * 64, "source": {}}])["b" * 64]
    assert "<title>Property | OpenMaterials</title>" in bare


def test_the_property_link_shows_the_base_id_and_keeps_the_full_id_in_the_anchor():
    """A route qualifier stays in the anchor and out of the link text. Markup in
    the variable is escaped in both."""
    page = build_share_stubs([{**_HOSTILE, "variable": "A<b>&c[x=nan,y=<z>]"}])["a" * 64]
    assert "<b>" not in page and "<z>" not in page
    m = re.search(r'<dt>Property</dt><dd><a href="([^"]*)">([^<]*)</a></dd>', page)
    assert m.group(2) == "A&lt;b&gt;&amp;c"
    assert parse_qs(urlsplit(html.unescape(m.group(1))).fragment) == {
        "node": ["A<b>&c[x=nan,y=<z>]"]}


def test_an_empty_string_condition_leaves_no_line():
    page = build_share_stubs([{**_HOSTILE, "conditions": {"a": "", "b": 1}}])["a" * 64]
    assert "<dt>Conditions</dt><dd>b = 1</dd>\n" in page


def test_every_value_page_links_the_site_icon():
    """A browser asks for /favicon.ico unless the page names an icon. The
    shell pages name assets/favicon.svg, and the value pages name it too."""
    for rid, page in build_share_stubs().items():
        assert '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">' in page, \
            rid[:12]
        assert '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">' in page
    for asset in ("favicon.svg", "apple-touch-icon.png"):
        assert (_REPO / "docs" / "assets" / asset).is_file(), asset
