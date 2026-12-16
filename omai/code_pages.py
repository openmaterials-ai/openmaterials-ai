"""Build docs/codes/<key>/index.html, one landing page per code on the map.

Every page is generated, never hand edited. Inputs, all under docs/data (plus
omai/data/mcg_benchmarks.json for public MaterialsCodeGraph benchmark links):

- ``codes.json``: what the code computes (its map representation), citation, DOI, license, URL;
- ``registry.json``: releases and visibility (a private code gets no public page);
- ``references/<key>.json``: the curated papers (the code, methods, applications), exported from Zotero
  by ``omai.refs_export``; without a file the page falls back to the citations in codes.json;
- ``code_pages.json``: the hand-written summary, tagline and links; a key without a summary gets a
  sentence derived from its representation, never invented prose;
- ``briefs/<key>.json``: the brief behind the detail sections and poster (``omai.briefs``);
- ``graph.json``: the map itself, for the code's submap (``omai.submap``);
- ``omai/data/mcg_benchmarks.json``: published MaterialsCodeGraph benchmark studies per code.

The page opens with the summary and links (including the poster download link), then the detail
sections, the submap with the quantities served, public runs where available, the releases, the
references and the citation line. Shared code-page styles live in ``docs/assets/code-page.css``.
Each code also gets a poster page at ``codes/<key>/infographic/`` (on a 1920 x 1080 canvas, not
indexed) that ``omai.code_cards`` screenshots into the LinkedIn poster and the 1200 x 630 social
card when Chrome is available; without Chrome a text card drawn as SVG and rasterized with
ImageMagick stays. The PNGs are a release artifact whose bytes depend on the build machine, the HTML
does not.

Run as::

    PYTHONPATH=. python -m omai.code_pages

The build is deterministic: the output depends only on the data files and this module.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

from omai import briefs, infographic, snapshots, submap

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data"
OMAI_DATA = ROOT / "omai" / "data"
OUT = ROOT / "docs" / "codes"
CARDS = ROOT / "docs" / "assets" / "og" / "codes"
POSTERS = ROOT / "docs" / "assets" / "infographics"
SITE = "https://openmaterials.ai"
GROUPS = {
    "code": ("The code", "The papers that describe the code; cite them when you use it."),
    "methods": ("Methods and inputs it builds on", "The methods the code implements and the inputs it relies on, as published."),
    "applications": ("Applications", "Highly cited studies that cite the code, with a few picked by hand."),
}
KEY = re.compile(r"[a-z0-9][a-z0-9.-]*")

MCG_DISCLOSURE = (
    "These runs were made on MaterialsCodeGraph, a paid service from Da Vinci Labs, "
    "which also builds this site. Each benchmark page links the run's public files with "
    "their SHA-256. Third-party pseudopotential and potential files are cited, not served."
)

UNIT_DISPLAY: dict[str, str] = {
    "A^2": "Å²",
    "GPa": "GPa",
    "J_per_K": "J/K",
    "J_per_K_per_mol": "J/(mol K)",
    "J_per_m2": "J/m²",
    "J_per_m3_per_K": "J/(m³ K)",
    "J_per_mol": "J/mol",
    "MW_per_m2_k": "MW/(m² K)",
    "Pa": "Pa",
    "Ry_per_bohr": "Ry/bohr",
    "Ry_per_bohr2": "Ry/bohr²",
    "Ry_per_bohr3": "Ry/bohr³",
    "W_per_m_per_K": "W/(m K)",
    "ampere": "A",
    "angstrom": "Å",
    "angstrom_cubed": "Å³",
    "angstrom_linear_THz": "Å THz",
    "angstrom_squared": "Å²",
    "angular_THz": "THz (angular)",
    "atm": "atm",
    "cm2_per_v_s": "cm²/(V s)",
    "cm^2/s": "cm²/s",
    "dimensionless": "dimensionless",
    "eV": "eV",
    "eV_per_A": "eV/Å",
    "eV_per_A2": "eV/Å²",
    "eV_per_A3": "eV/Å³",
    "eV_per_K": "eV/K",
    "ev": "eV",
    "ev_per_atom": "eV/atom",
    "gram_per_cm3": "g/cm³",
    "inverse_cm": "cm⁻¹",
    "joule": "J",
    "kJ_per_mol": "kJ/mol",
    "kbar": "kbar",
    "kelvin": "K",
    "kg_per_m3": "kg/m³",
    "km_per_s": "km/s",
    "linear_THz": "THz",
    "mm2_per_s": "mm²/s",
    "ms_per_cm": "mS/cm",
    "mu_B": "μB",
    "muv_per_k": "μV/K",
    "per_cm3": "cm⁻³",
    "per_ev": "eV⁻¹",
    "per_kelvin": "K⁻¹",
    "per_linear_THz": "THz⁻¹",
    "picosecond": "ps",
    "ry": "Ry",
    "s_per_m": "S/m",
    "siemens": "S",
    "volt": "V",
}

_SUP = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


def format_unit(unit: str | None) -> str:
    """Turn an internal representation unit token into readable scientific notation."""
    if not unit:
        return ""
    return UNIT_DISPLAY.get(unit, unit.replace("_per_", "/").replace("_", " "))


def _sci_replace(m: re.Match[str]) -> str:
    mant, exp = m.group(1), m.group(2).lstrip("+")
    return f"{mant} × 10{exp.translate(_SUP)}"


def format_prose(text: str) -> str:
    """Typeset units and numbers in visible prose while leaving machine syntax untouched."""
    s = text.replace("+/-", "±")
    s = re.sub(r"\b(m|k|G|M)?W/m2/K\b", r"\1W/(m² K)", s)
    s = re.sub(r"\b(m|k|G|M)?W/m/K\b", r"\1W/(m K)", s)
    s = re.sub(r"\b(m|k)?eV/A\^3\b", r"\1eV/Å³", s)
    s = re.sub(r"\b(m|k)?eV/A\^2\b", r"\1eV/Å²", s)
    s = re.sub(r"\b(m|k)?eV/A\b", r"\1eV/Å", s)
    s = re.sub(r"\bg/cm3\b", "g/cm³", s)
    s = re.sub(r"\bcm\^2/\(V s\)", "cm²/(V s)", s)
    s = re.sub(r"\bcm\^2/s\b", "cm²/s", s)
    s = re.sub(r"\b(\d+(?:\.\d+)?)\s+A\^-3\b", r"\1 Å⁻³", s)
    s = re.sub(r"\b(\d+(?:\.\d+)?)\s+A\^3\b", r"\1 Å³", s)
    s = re.sub(r"\b(\d+(?:\.\d+)?)\s+A\^2\b", r"\1 Å²", s)
    s = re.sub(r"\b(\d+(?:\.\d+)?)\s+A(?=$|[\s.,;:)])", r"\1 Å", s)
    s = re.sub(r"(?<!\* )\b(\d+(?:\.\d+)?)e([+-]?\d+)\b", _sci_replace, s)
    s = re.sub(r"\bmuB\b", "μB", s)
    s = s.replace("Nose-Hoover", "Nosé-Hoover")
    s = s.replace("Gruneisen", "Grüneisen")
    return s


def license_label(license_: str, releases: list[dict]) -> str:
    """Format the code's license line, noting earlier release licenses when a code relicensed."""
    if not license_:
        return ""
    if releases:
        latest = releases[0]
        latest_spdx = (latest.get("spdx") or "").strip()
        latest_ver = (latest.get("version") or latest.get("tag") or "").strip()
        earlier: list[str] = []
        for r in releases[1:]:
            spdx = (r.get("spdx") or "").strip()
            if spdx and spdx != latest_spdx and spdx not in earlier:
                earlier.append(spdx)
        if latest_spdx and latest_ver and earlier:
            return f"License: {latest_spdx} ({latest_ver}). Earlier releases on record are {', '.join(earlier)}."
    return f"License: {license_}"


def quantities(n: int) -> str:
    return f"{n} quantit{'y' if n == 1 else 'ies'}"


def esc(s: object) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def load_mcg_benchmarks() -> dict[str, list[dict]]:
    path = OMAI_DATA / "mcg_benchmarks.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def display_name(key: str, rep: dict) -> str:
    return next((e.get("name") for e in rep.values() if e.get("name")), key)


def node_groups(rep: dict) -> list[dict]:
    """Nodes grouped by citation, largest group first, so the primary citation is the one serving most quantities."""
    groups: dict[tuple, dict] = {}
    for node, e in sorted(rep.items()):
        k = ((e.get("citation") or "").strip(), (e.get("doi") or "").strip())
        g = groups.setdefault(k, {"citation": k[0], "doi": k[1], "nodes": []})
        g["nodes"].append(node)
    out = sorted(groups.values(), key=lambda g: (-len(g["nodes"]), g["citation"]))
    return out


def ref_line(r: dict) -> str:
    authors = r.get("authors") or []
    shown = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
    bits = [esc(shown)] if shown else []
    bits.append("<cite>" + esc(r["title"]) + "</cite>")
    tail = ", ".join(x for x in (r.get("journal"), str(r["year"]) if r.get("year") else "") if x)
    if tail:
        bits.append(esc(tail))
    doi = r.get("doi")
    link = f' <a href="https://doi.org/{esc(doi)}" rel="noopener">doi.org/{esc(doi)}</a>' if doi else ""
    return "<li>" + ", ".join(bits) + "." + link + "</li>"


def card_svg(name: str, tagline: str, n_nodes: int) -> str:
    # 1200 x 630, the site's paper tone; long names shrink so they stay on one line
    size = 112 if len(name) <= 12 else 84 if len(name) <= 20 else 60
    tag_size = 34 if len(tagline) <= 48 else 28 if len(tagline) <= 60 else 22
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">'
        '<rect width="1200" height="630" fill="#F4F1EA"/>'
        '<text x="80" y="120" font-family="DejaVu Sans, sans-serif" font-size="28" fill="#4D4D4D">openmaterials.ai / codes</text>'
        f'<text x="80" y="330" font-family="DejaVu Serif, serif" font-size="{size}" fill="#171717">{esc(name)}</text>'
        f'<text x="80" y="410" font-family="DejaVu Sans, sans-serif" font-size="{tag_size}" fill="#4D4D4D">{esc(tagline)}</text>'
        f'<text x="80" y="540" font-family="DejaVu Sans Mono, monospace" font-size="28" fill="#4D4D4D">'
        f'{quantities(n_nodes)} on the map</text></svg>\n'
    )


def rasterize(svg_path: Path, png_path: Path) -> None:
    conv = shutil.which("convert")
    if conv:
        subprocess.run([conv, str(svg_path), "-define", "png:exclude-chunks=date,time", str(png_path)], check=True)


def _mcg_runs_section(key: str, runs: list[dict]) -> str:
    if not runs:
        return ""
    src = quote(f"omai-code-{key}", safe="")
    items = []
    for r in runs:
        slug = r["slug"]
        href = f"https://materialscodegraph.com/research/{quote(slug, safe='')}/?src={src}"
        cat = f'<span class="mcg-run-cat">{esc(r["category"])}</span>' if r.get("category") else ""
        summary = f'<p class="mcg-run-summary">{esc(r["summary"])}</p>' if r.get("summary") else ""
        items.append(
            f'<li><div class="mcg-run-head">'
            f'<a class="mcg-run-title" href="{esc(href)}" rel="noopener">{esc(r["title"])}</a>{cat}'
            f'</div>{summary}</li>'
        )
    count = f'{len(runs)} published benchmark{"s" if len(runs) != 1 else ""} with public files'
    return (
        '<section class="gsec" id="runs">'
        '<h2>Runs of this code with public files</h2>'
        f'<p class="mcg-disclosure">{esc(MCG_DISCLOSURE)}</p>'
        f'<p class="mcg-count">{esc(count)}</p>'
        f'<ul class="mcg-runs">{"".join(items)}</ul>'
        '</section>'
    )


def page(key: str, rep: dict, reg: dict, refs: dict | None, text: dict, has_card: bool, brief: dict | None = None,
         graph: dict | None = None, has_poster: bool = False, share: str = "",
         mcg_runs: list[dict] | None = None) -> str:
    name = display_name(key, rep)
    nodes = sorted(rep)
    tagline = format_prose(text.get("tagline") or f"{quantities(len(nodes))} on the OpenMaterials map.")
    summary = format_prose(text.get("summary") or (
        f"{name} has a representation on the OpenMaterials map: a record of the quantities it computes, "
        f"through which interface, with a citation and its license. It serves {quantities(len(nodes))}, listed below."
    ))
    groups = node_groups(rep)
    primary = next((g for g in groups if g["citation"]), None)
    url = next((e.get("url") for e in rep.values() if e.get("url")), "")
    license_ = next((e.get("license") for e in rep.values() if e.get("license")), "")
    releases = sorted(reg.get("releases") or [], key=lambda r: r.get("released") or "", reverse=True)
    lic_text = license_label(license_, releases)
    canonical = f"{SITE}/codes/{key}/"
    embed_abs = f"{share}?embed=1" if share else f"{SITE}/map/?embed=1#code={quote(key, safe='')}"
    snippet = f'<iframe src="{embed_abs}" title="{name} on the OpenMaterials map" width="100%" height="480" loading="lazy" style="border:1px solid #EBEBEB;border-radius:6px"></iframe>'
    og_image = f"{SITE}/assets/og/codes/{key}.png" if has_card else f"{SITE}/assets/og.png"
    description = tagline if tagline.endswith(".") else tagline + "."

    def http(u: str | None) -> str:
        return u if u and u.startswith(("https://", "http://")) else ""

    links = []
    if http(text.get("website")):
        links.append(f'<a href="{esc(text["website"])}" rel="noopener">Website</a>')
    if http(text.get("docs")):
        links.append(f'<a href="{esc(text["docs"])}" rel="noopener">Documentation</a>')
    if http(url) and url != text.get("website"):
        links.append(f'<a href="{esc(url)}" rel="noopener">Repository</a>')
    links.append(f'<a href="../../map/#code={quote(key, safe="")}">On the map</a>')
    links.append('<a href="../">All codes</a>')

    meta_bits = []
    if lic_text:
        meta_bits.append(f'<span class="code-license">{esc(lic_text)}</span>')
    if brief:
        meta_bits.append('<a href="infographic/">Poster page</a>')
        if has_poster:
            meta_bits.append(f'<a href="../../assets/infographics/{esc(key)}.png" download>Download the poster (PNG, 1920 × 1080)</a>')
    meta_html = f'<p class="code-meta">{"".join(meta_bits)}</p>' if meta_bits else ""

    detail_html = ""
    if brief and brief.get("detail"):
        detail_html = '<section class="gsec" id="detail"><h2>In more detail</h2>' + "".join(
            f'<h3>{esc(format_prose(d["heading"]))}</h3><p>{infographic._linked(brief, format_prose(d["text"]))}</p>'
            for d in brief["detail"]
        ) + "</section>"
    submap_html = submap.svg(graph, set(nodes), fit_under=760) if graph else ""

    served = "".join(
        f'<li><div class="serves-head"><a href="../../map/#node={quote(n, safe="")}"><span class="bib-node">{esc(n)}</span></a>'
        + (f'<span class="bib-unit">{esc(format_unit(rep[n]["unit"]))}</span>' if rep[n].get("unit") else "")
        + "</div>"
        + (f'<span class="bib-api">{esc(rep[n]["api"])}</span>' if rep[n].get("api") else "")
        + "</li>"
        for n in nodes
    )

    runs_html = _mcg_runs_section(key, mcg_runs or [])

    rel_html = ""
    if releases:
        rows = "".join(
            f'<tr><td>{esc(r.get("version") or r.get("tag"))}</td><td>{esc(r.get("released") or "")}</td><td>{esc(r.get("spdx") or "")}</td></tr>'
            for r in releases
        )
        rel_html = (
            '<section class="gsec" id="releases"><h2>Releases on record</h2>'
            "<p>Versions on record for this code, with the license read from the release itself.</p>"
            f'<table class="releases"><thead><tr><th>Version</th><th>Released</th><th>License</th></tr></thead><tbody>{rows}</tbody></table></section>'
        )

    ref_sections = ""
    if refs and any(refs.get(g) for g in GROUPS):
        for g, (title, lead) in GROUPS.items():
            items = refs.get(g) or []
            if items:
                ref_sections += f'<h3 id="refs-{g}">{title}</h3><p>{lead}</p><ol class="refs">{"".join(ref_line(r) for r in items)}</ol>'
            elif g == "applications":
                ref_sections += f'<h3 id="refs-{g}">{title}</h3><p>No independent study using {esc(name)} is on record here yet. The list fills in when one is verified.</p>'
    else:
        ref_sections += "<p>No curated reference list yet. The citations recorded on the map representation are listed under How to cite.</p>"

    cite_html = ""
    if primary:
        cite_html = f'<p class="bib-cite">{esc(primary["citation"])}</p>'
        if primary["doi"]:
            cite_html += f'<p><a href="https://doi.org/{esc(primary["doi"])}" rel="noopener">doi.org/{esc(primary["doi"])}</a></p>'
        for g in groups[1:]:
            if g["citation"]:
                cite_html += (
                    f'<p class="bib-cite bib-cite-more"><span class="bib-cite-for">for {esc(", ".join(g["nodes"]))}:</span> {esc(g["citation"])}'
                    + (f' <a href="https://doi.org/{esc(g["doi"])}" rel="noopener">doi.org/{esc(g["doi"])}</a>' if g["doi"] else "")
                    + "</p>"
                )
    else:
        cite_html = '<p class="empty">No citation recorded on the map representation.</p>'

    toc = [("about", f"What {name} is")]
    if detail_html:
        toc.append(("detail", "In more detail"))
    toc.append(("serves", "On the map"))
    if runs_html:
        toc.append(("runs", "Public runs"))
    if rel_html:
        toc.append(("releases", "Releases"))
    toc += [("references", "References"), ("cite", "How to cite")]
    toc_html = "".join(f'<a href="#{a}">{esc(t)}</a>' for a, t in toc)
    extra_sections = "".join(f"\n      {part}\n" for part in (runs_html, rel_html) if part)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(name)} | OpenMaterials</title>
<meta name="description" content="{esc(description)} {esc(name)} on the OpenMaterials map: the quantities it computes, the papers that describe it, and studies that cite it.">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#F4F1EA" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0F0E0C" media="(prefers-color-scheme: dark)">
<link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="../../assets/apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="openmaterials.ai">
<meta property="og:title" content="{esc(name)} | OpenMaterials">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{og_image}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(name)}: {esc(description)} {quantities(len(nodes))} on the OpenMaterials map.">
<meta name="twitter:card" content="summary_large_image">
<script>try{{const t=localStorage.getItem('theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}}catch{{}}</script>
<link rel="preload" href="../../assets/fonts/newsreader-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="../../assets/fonts/jetbrains-mono-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="../../assets/site.css">
<link rel="stylesheet" href="../../assets/code-page.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
<div data-site-header></div>

<main class="frame" id="main">
  <header class="page-head">
    <p class="eyebrow">Code</p>
    <h1>{esc(name)}</h1>
    <p class="lede">{esc(tagline)}</p>
  </header>

  <div class="page-body">
    <nav class="toc gtoc" aria-label="Contents">{toc_html}</nav>

    <article class="prose gwrap">
      <section class="gsec" id="about">
        <h2>What {esc(name)} is</h2>
        <p>{esc(summary)}</p>
        <p class="code-links">{"".join(links)}</p>
        {meta_html}
      </section>

      {detail_html}

      <section class="gsec" id="serves">
        <h2>What it computes on the map</h2>
        <p>{quantities(len(nodes))}, drawn by tier with the data flow between them. Dashed boxes are intermediate quantities. Select one for its formula and the other codes that compute it.</p>
        <figure class="submap-figure">
          <div class="submap">{submap_html}</div>
          <figcaption>
            <a href="../../map/#code={quote(key, safe='')}">Open the full map</a>{f'<a href="{esc(share)}">Share this submap</a>' if share else ""}
            <details><summary>Embed this submap</summary><pre>{esc(snippet)}</pre></details>
          </figcaption>
        </figure>
        <p>Each quantity with the interface the representation records.</p>
        <ul class="serves">{served}</ul>
      </section>
{extra_sections}
      <section class="gsec" id="references">
        <h2>References</h2>
        {ref_sections}
      </section>

      <section class="gsec" id="cite">
        <h2>How to cite</h2>
        {cite_html}
      </section>
    </article>
  </div>
</main>
<div data-site-footer></div>
<script src="../../assets/site.js"></script>
</body>
</html>
"""


def build(write_cards: bool = True) -> list[str]:
    codes = load("codes.json")
    registry = load("registry.json").get("code", {})
    texts = load("code_pages.json")
    graph = load("graph.json")
    latest = load("v/index.json")["latest"]
    snap = load(f"v/{latest}.json")
    mcg = load_mcg_benchmarks()
    built = []
    for key in sorted(codes):
        if not KEY.fullmatch(key):
            raise ValueError(f"code key {key!r} is not a safe path segment")
        reg = registry.get(key) or {}
        if reg.get("visibility") == "private":
            continue
        refs_path = DATA / "references" / f"{key}.json"
        refs = json.loads(refs_path.read_text(encoding="utf-8")) if refs_path.exists() else None
        text = texts.get(key) or {}
        rep = codes[key]
        if write_cards:
            CARDS.mkdir(parents=True, exist_ok=True)
            svg = CARDS / f"{key}.svg"
            svg.write_text(card_svg(display_name(key, rep), text.get("tagline") or f"{quantities(len(rep))} on the OpenMaterials map.", len(rep)), encoding="utf-8")
            rasterize(svg, CARDS / f"{key}.png")
        has_card = (CARDS / f"{key}.png").exists()
        has_poster = (POSTERS / f"{key}.png").exists()
        brief = briefs.load(key)
        if brief:
            problems = briefs.validate(brief, refs)
            if problems:
                raise ValueError(f"brief {key}: " + "; ".join(problems))
        out = OUT / key / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        share = f"{SITE}/m/{latest[:12]}/{snapshots.encode(snap, snap['codes'][key]['nodes'])}" if key in snap["codes"] else ""
        out.write_text(
            page(key, rep, reg, refs, text, has_card, brief, graph, has_poster, share, mcg.get(key)),
            encoding="utf-8",
        )
        poster = OUT / key / "infographic" / "index.html"
        if brief:
            poster.parent.mkdir(parents=True, exist_ok=True)
            own = infographic.self_reported(brief, refs)
            poster.write_text(infographic.poster_page(brief, display_name(key, rep), key, self_reported=own), encoding="utf-8")
            (poster.parent / "card.html").write_text(infographic.poster_page(brief, display_name(key, rep), key, mode="card"), encoding="utf-8")
        elif poster.exists():
            shutil.rmtree(poster.parent)
        built.append(key)
    for stale in OUT.iterdir():  # a key dropped from codes.json takes its page with it
        if stale.is_dir() and stale.name not in built:
            shutil.rmtree(stale)
    return built


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    keys = build(write_cards="--no-cards" not in args)
    print(f"{len(keys)} code pages under docs/codes/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
