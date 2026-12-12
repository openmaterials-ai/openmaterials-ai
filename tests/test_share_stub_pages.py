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
    sitemap_paths,
    write_share_stubs,
    write_sitemap,
)

_REPO = Path(__file__).resolve().parents[1]
_PLAY = _REPO / "docs" / "play" / "index.html"
_SHARE_DIR = _REPO / "docs" / "i"
_TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]*)">')
_DATASHEET_RE = re.compile(r'<a class="btn btn--primary btn--sm" href="(/play/#id=[0-9a-f]{64})">Open the datasheet</a>')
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


def test_stub_carries_the_unfurl_metadata_shell_and_stays_put():
    """Each page is the crawler surface AND a styled site page: header, footer,
    theme-init, site.css, site.js, .frame, .page-head, .ledger, content-hash
    stamp, OG metadata, and an ordinary datasheet link. No refresh and no
    redirect, so the page does not move a reader away."""
    stubs = build_share_stubs()
    for rid, page in stubs.items():
        assert 'http-equiv="refresh"' not in page and "location." not in page, rid[:12]
        for needle in (
            '<meta property="og:site_name" content="openmaterials.ai">',
            '<meta property="og:image" content="https://openmaterials.ai/assets/og.png">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            '<meta property="og:image:alt" content="',
            '<meta name="twitter:card" content="summary_large_image">',
            '<link rel="canonical"',
            '<link rel="stylesheet" href="/assets/site.css">',
            "localStorage.getItem('theme')",
            '<div data-site-header></div>',
            '<div data-site-footer data-variant="compact"></div>',
            '<script src="/assets/site.js"></script>',
            '<main class="frame" id="main">',
            '<header class="page-head value-head">',
            '<dl class="ledger">',
            f'<span class="value-hash" title="{rid}">{rid[:12]}</span>',
            "<h1>",
            '<meta name="description" content="',
            ">Open the datasheet</a>",
        ):
            assert needle in page, f"{rid[:12]}: stub is missing {needle!r}"


def test_value_and_human_citation_ride_in_the_description():
    """The og:description and meta description state the value (six significant
    digits, with uncertainty when committed) and units, the record's kind, and
    a human-readable citation (never raw paper: slugs), repeated in a visible
    paragraph for non-JS clients."""
    insts = build_instances()
    stubs = build_share_stubs(insts)
    for e in insts:
        page = stubs[e["id"]]
        m = re.search(r'<meta property="og:description" content="([^"]*)">', page)
        assert m, f"{e['id'][:12]}: no og:description"
        md = re.search(r'<meta name="description" content="([^"]*)">', page)
        assert md and md.group(1) == m.group(1), f"{e['id'][:12]}: meta description differs"
        desc_text = html.unescape(m.group(1))
        assert "paper:" not in desc_text, f"{e['id'][:12]}: raw paper: slug leaked into description"
        assert "paper:" not in page, f"{e['id'][:12]}: raw paper: slug leaked into value page"
        unc = e.get("uncertainty")
        value = _card_number(e["value"]) + (
            f" \u00b1 {_card_number(unc)}" if unc is not None else "")
        assert desc_text.startswith(f"{value} {e['units']} ({e['source']['kind']}, "), desc_text
        assert desc_text.endswith(") is a committed value on the OpenMaterials map."), desc_text
        said = desc_text.removesuffix(" is a committed value on the OpenMaterials map.")
        p = re.search(r"^<p>([^<]*)</p>$", page, re.M)
        assert p and html.unescape(p.group(1)).endswith(f": {said}."), \
            f"{e['id'][:12]}: no visible value paragraph"


def test_every_interpolated_field_is_html_escaped():
    """A material, condition or ref carrying &, <, >, or a quote is escaped,
    never injected raw into the page (the same real-values bar the projection
    holds), in the heading and the record columns alike."""
    page = build_share_stubs([_HOSTILE])["a" * 64]
    assert "A & B" not in page and 'B "x"' not in page, "a special char leaked raw"
    for entity in ("&amp;", "&quot;", "&lt;", "&gt;"):
        assert entity in page, f"expected {entity} in the escaped stub"
    assert "<h1>Band gap of A &amp; B &quot;x&quot; &lt;y&gt;</h1>" in page
    assert "<div><dt>Material</dt><dd>A &amp; B &quot;x&quot; &lt;y&gt;</dd></div>" in page
    assert "<li>note&lt; = q&quot;&amp;</li>" in page
    assert "<div><dt>Source</dt><dd>simulation, code&amp;&lt;&gt;</dd></div>" in page
    desc = ("1.1 eV (simulation, source code&amp;&lt;&gt;) is a committed value "
            "on the OpenMaterials map.")
    assert f'<meta name="description" content="{desc}">' in page
    assert f'<meta property="og:description" content="{desc}">' in page


def test_the_record_columns_state_the_committed_record_with_units():
    """Each page lists Property (linked to /map/), Material, Value, Conditions
    with units (never bare T = <number>), Source with human citation, and full
    Record id."""
    insts = build_instances()
    stubs = build_share_stubs(insts)
    for e in insts:
        page = stubs[e["id"]]
        body = page[page.index('<section class="value-body">'):page.index('</section>')]
        labels = re.findall(r"<dt>([^<]*)</dt>", body)
        assert labels == ["Property", "Material", "Value", "Source", "Record"], e["id"][:12]
        href = "/map/#node=" + quote(e["variable"], safe="")
        base = re.sub(r"\[.*$", "", e["variable"])
        assert f'<div><dt>Property</dt><dd><a href="{html.escape(href)}">' \
               f'{html.escape(base)}</a></dd></div>' in body, e["id"][:12]
        assert f'<div><dt>Value</dt><dd class="mono">{html.escape(_card_number(e["value"]))}' in body
        assert f"{html.escape(e['units'])}</dd></div>" in body
        assert f"<div><dt>Source</dt><dd>{e['source']['kind']}, " in body
        cond_items = [html.unescape(m) for m in re.findall(r"<li>([^<]*)</li>", body)]
        keys = [item.split(" = ", 1)[0] for item in cond_items]
        assert keys == list(e["conditions"]), e["id"][:12]
        for item in cond_items:
            # T must never print as a bare number without K
            assert not re.fullmatch(r"T = [0-9.]+", item), f"{e['id'][:12]}: bare T without unit: {item!r}"
        assert f"<div><dt>Record</dt><dd><code>{e['id']}</code></dd></div>" in body
        assert "None" not in body and "null" not in body
    # Spot-check Isaeva 2019 a-Si 50 K specifically
    isaeva = stubs["01c992bc17b0d51bc2da4eac8711d151b8ac9034e8d49b17bb5d3072877a027a"]
    assert "<li>T = 50 K</li>" in isaeva
    assert "Nat. Commun. 10, 3853 (2019)" in isaeva
    assert "doi:10.1038/s41467-019-11572-4" in isaeva


def test_an_empty_field_leaves_its_row_out():
    """A bare record prints only its id. Neither None nor null reaches the page."""
    page = build_share_stubs([{"id": "b" * 64, "source": {}, "conditions": {"x": None}}])
    page = page["b" * 64]
    body = page[page.index('<section class="value-body">'):page.index('</section>')]
    assert re.findall(r"<dt>([^<]*)</dt>", body) == ["Record"]
    assert f"<div><dt>Record</dt><dd><code>{'b' * 64}</code></dd></div>" in body
    assert "<h2>Quantity</h2>" not in body and "<h2>Conditions</h2>" not in body
    assert "None" not in page and "null" not in page
    only_kind = build_share_stubs([{**_HOSTILE, "source": {"kind": "measurement"}}])
    assert "<div><dt>Source</dt><dd>measurement</dd></div>" in only_kind["a" * 64]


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


def test_the_fixed_paragraphs_and_mcg_disclosure_respect_record_kind():
    """Every value page carries the committed note once. Simulation pages carry
    the accurate MaterialsCodeGraph disclosure (?src=omai-value, SHA-256 record,
    never 'permanent record', never app.materialscodegraph.com). The 6
    measurement pages carry ZERO MaterialsCodeGraph copy or link."""
    text = map_data.VALUE_PAGE_TEXT
    assert text["committed"] == (
        "This value is committed to the OpenMaterials map, a versioned map of physical "
        "quantities and the formulas that connect them. The record names its source and "
        "conditions. Map data is licensed CC BY 4.0.")
    assert text["mcg_url"] == "https://materialscodegraph.com/?src=omai-value#hero-connect"
    mcg = (
        '<p class="value-mcg">'
        '<a href="https://materialscodegraph.com/?src=omai-value#hero-connect">MaterialsCodeGraph</a>'
        ', a paid service from Da Vinci Labs (which also builds this site), runs simulation codes '
        'for AI agents over MCP. Each run gets a binding quote before it starts and a SHA-256 '
        'record of its input and output files after it.</p>\n'
    )
    insts = build_instances()
    stubs = build_share_stubs(insts)
    meas_count = 0
    sim_count = 0
    for e in insts:
        rid = e["id"]
        page = stubs[rid]
        assert "permanent record" not in page, rid[:12]
        assert "app.materialscodegraph.com" not in page, rid[:12]
        assert "?ref=omai-value" not in page, rid[:12]
        assert page.count(text["committed"]) == 1, rid[:12]
        if e["source"]["kind"] == "measurement":
            meas_count += 1
            assert "MaterialsCodeGraph" not in page, f"measurement {rid[:12]} must not show MCG"
            assert "materialscodegraph.com" not in page, f"measurement {rid[:12]} must not link MCG"
        else:
            sim_count += 1
            assert mcg in page, rid[:12]
            assert page.count("MaterialsCodeGraph") == 1, rid[:12]
            assert page.count("materialscodegraph.com") == 1, rid[:12]
    assert meas_count == 6 and sim_count == len(insts) - 6


def test_a_hostile_name_stays_escaped_in_the_heading_and_the_description():
    """The name reaches the h1, and the value and source reach the meta
    description. Markup in either is escaped, never live."""
    hostile = {**_HOSTILE, "material": '<script>"x" & \'y\'',
               "source": {"kind": "simulation", "ref": '"><script>'}}
    page = build_share_stubs([hostile])["a" * 64]
    assert '<script>"x"' not in page and '"><script>' not in page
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
# The sitemap derives code pages dynamically, then lists every value page.
# --------------------------------------------------------------------------

def test_the_sitemap_derives_codes_dynamically_and_adds_each_value(tmp_path):
    """Static sections + sorted codes/<slug>/ from codes.json (or registry.json),
    then one /i/<id>/ per committed value in sorted order."""
    built = build_sitemap()
    assert (_REPO / "docs" / "sitemap.xml").read_text() == built, \
        "docs/sitemap.xml is stale. Rerun python -m omai.map_data"
    codes = json.loads((_REPO / "docs" / "data" / "codes.json").read_text())
    expected_static = 9 + len(codes) + 7
    assert "plots/" in SITEMAP_PATHS
    assert len(SITEMAP_PATHS) == expected_static and len(set(SITEMAP_PATHS)) == expected_static
    locs = re.findall(r"<loc>([^<]+)</loc>", built)
    assert locs[:expected_static] == [f"https://openmaterials.ai/{p}" for p in SITEMAP_PATHS]
    ids = sorted(e["id"] for e in build_instances())
    assert locs[expected_static:] == [f"https://openmaterials.ai/i/{rid}/" for rid in ids]
    fewer = build_sitemap([{"id": rid} for rid in ids[1:]])
    assert f"/i/{ids[0]}/" not in fewer and fewer.count("<loc>") == expected_static + len(ids) - 1
    assert write_sitemap(tmp_path / "sitemap.xml").read_text() == built
    # Dynamic derivation from a custom data_dir (codes.json and registry.json fallback)
    d1 = tmp_path / "d1"
    d1.mkdir()
    (d1 / "codes.json").write_text(json.dumps({"beta": {}, "alpha": {}}))
    p1 = sitemap_paths(d1)
    assert "codes/alpha/" in p1 and "codes/beta/" in p1
    assert p1.index("codes/alpha/") < p1.index("codes/beta/")
    d2 = tmp_path / "d2"
    d2.mkdir()
    (d2 / "registry.json").write_text(json.dumps({"code": {"gamma": {}}}))
    assert "codes/gamma/" in sitemap_paths(d2)


# --------------------------------------------------------------------------
# #id= stays the resolver the page links into.
# --------------------------------------------------------------------------

def test_id_fragment_remains_the_resolver():
    """A page's link into /play/#id=<id> opens the datasheet: the page still
    routes #id=<hash> through the resolver."""
    html_text = _PLAY.read_text()
    assert "function resolveInstanceById" in html_text
    assert "id=([0-9a-fA-F]+)" in html_text, "the #id= router is gone"


def test_titles_name_the_value_and_tell_different_values_apart():
    """The title and og:title read "{name}: {value} | OpenMaterials", so two
    committed records with a different name or value get different titles. Two
    records with one name and one value, from two sources, may share a title.
    A value with no number keeps the name alone."""
    stubs = build_share_stubs()
    pairs_by_title: dict[str, set] = {}
    for page in stubs.values():
        name = re.search(r"<h1>([^<]*)</h1>", page).group(1)
        value = re.search(r'<dt>Value</dt><dd[^>]*>([^<]*)</dd>', page)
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
    assert "<li>b = 1</li>\n" in page
    assert "a =" not in page


def test_every_value_page_links_the_site_icon():
    """A browser asks for /favicon.ico unless the page names an icon. The
    shell pages name assets/favicon.svg, and the value pages name it too."""
    for rid, page in build_share_stubs().items():
        assert '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">' in page, \
            rid[:12]
        assert '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">' in page
    for asset in ("favicon.svg", "apple-touch-icon.png"):
        assert (_REPO / "docs" / "assets" / asset).is_file(), asset
