"""Security and build-hygiene guards for the published map and static site.

1. Map validation guard refusing ``<``, ``>``, and ``"`` in node IDs and display
   names (stored XSS defense for contributor PRs merged into map data).
2. Vendored KaTeX is >= 0.16.11 (past CVE-2024-28243..28246) with all assets
   present, and the legacy docs/map-lab prototypes (which ran KaTeX with
   trust: true) are gone.
3. Root /favicon.ico, docs/.nojekyll, docs/.assetsignore, CITATION.cff, and
   NOTICE stay in place and valid.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from omai.map_data import DOMAINS, build_catalog, build_graph_dict
from omai.snapshots import build_snapshot

_REPO = Path(__file__).resolve().parents[1]
_DOCS = _REPO / "docs"
_FORBIDDEN_HTML_CHARS = ("<", ">", '"')


def _assert_safe_identifiers(items: list[tuple[str, str]]) -> None:
    """Refuse ``<``, ``>``, and ``"`` in any map node ID or display name."""
    bad = [
        (label, value)
        for label, value in items
        if any(ch in value for ch in _FORBIDDEN_HTML_CHARS)
    ]
    if bad:
        raise ValueError(f"forbidden HTML characters (<, >, \") in map identifiers: {bad}")


def test_map_node_ids_and_display_names_refuse_html_characters():
    """No map node ID, alias name, snapshot display name, or code display name
    may contain ``<``, ``>``, or ``"``."""
    graph = build_graph_dict(DOMAINS)
    snap = build_snapshot()
    catalog = build_catalog(DOMAINS)
    committed_graph = json.loads((_DOCS / "data" / "graph.json").read_text())
    codes = json.loads((_DOCS / "data" / "codes.json").read_text())

    items: list[tuple[str, str]] = []
    for n in graph["nodes"]:
        items.append(("graph.id", str(n["id"])))
        for former in n.get("names", []):
            items.append(("graph.names", str(former)))
    for n in committed_graph["nodes"]:
        items.append(("committed_graph.id", str(n["id"])))
    for n in catalog:
        items.append(("catalog.id", str(n["id"])))
    for n in snap["nodes"]:
        items.append(("snapshot.id", str(n["id"])))
        items.append(("snapshot.name", str(n.get("name") or "")))
    for slug, entries in codes.items():
        items.append(("codes.slug", str(slug)))
        for rec in entries.values():
            items.append((f"codes.{slug}.name", str(rec.get("name") or "")))

    assert len(items) > 100
    _assert_safe_identifiers(items)


@pytest.mark.parametrize("bad_value", ["Node<x>", "Node>y", 'Node"z'])
def test_html_safety_validator_rejects_forbidden_characters(bad_value: str):
    with pytest.raises(ValueError, match="forbidden HTML characters"):
        _assert_safe_identifiers([("node.id", bad_value)])
    with pytest.raises(ValueError, match="forbidden HTML characters"):
        _assert_safe_identifiers([("node.name", bad_value)])


def test_vendored_katex_is_patched_and_complete():
    """Vendored KaTeX must be >= 0.16.11 (fixes CVE-2024-28243..28246) with JS,
    CSS, auto-render, and every woff2 font referenced by the stylesheet."""
    dist = _DOCS / "assets" / "vendor" / "katex" / "dist"
    js = (dist / "katex.min.js").read_text()
    css = (dist / "katex.min.css").read_text()
    assert (dist / "contrib" / "auto-render.min.js").is_file()

    m = re.search(r'katex-version:after\{content:"(\d+)\.(\d+)\.(\d+)"\}', css)
    assert m, "KaTeX version missing from katex.min.css"
    ver = tuple(int(x) for x in m.groups())
    assert ver >= (0, 16, 11), f"KaTeX {ver} is vulnerable to CVE-2024-28243..28246"
    ver_str = ".".join(str(x) for x in ver)
    assert ver_str in js, f"katex.min.js does not carry version {ver_str}"
    assert f"KaTeX {ver_str}" in (_REPO / "THIRD_PARTY_NOTICES").read_text()

    fonts = re.findall(r"url\((fonts/[^)]+)\)", css)
    assert len(fonts) == 20
    for rel in fonts:
        assert (dist / rel).is_file(), f"missing KaTeX font {rel}"


def test_legacy_map_lab_removed_and_build_hygiene_files_present():
    assert not (_DOCS / "map-lab").exists(), "dead docs/map-lab must stay deleted"
    assert (_DOCS / ".nojekyll").is_file()
    assetsignore = (_DOCS / ".assetsignore").read_text().splitlines()
    for pattern in ("*.test.js", "*.md", "openmaterials.tex", "assets/og/codes/*.svg"):
        assert pattern in assetsignore, f"docs/.assetsignore missing {pattern}"
    favicon = (_DOCS / "favicon.ico").read_bytes()
    assert favicon[:4] == b"\x00\x00\x01\x00" and len(favicon) > 512, "invalid docs/favicon.ico"


def test_citation_cff_and_notice_metadata():
    cff = (_REPO / "CITATION.cff").read_text()
    # Zenodo's CITATION.cff reader takes one SPDX string and refuses a list
    # ("license": ["Not a valid string."]), so the code licence is the field
    # and the data licence is stated in the message.
    assert re.findall(r"^license:.*$", cff, re.M) == ["license: Apache-2.0"]
    assert re.search(r"^title: \S", cff, re.M)
    # The concept DOI Zenodo minted for v0.9.0 resolves to the newest version.
    assert re.findall(r"^doi:.*$", cff, re.M) == ['doi: "10.5281/zenodo.25167524"']
    assert "CC-BY-4.0" in cff and "LICENSE-DATA" in cff
    assert re.search(r'^authors:\n  - name: "Da Vinci Labs"$', cff, re.M)
    assert re.search(r'^version:\s*"?\d+\.\d+\.\d+"?$', cff, re.M)
    assert re.search(r'^date-released:\s*"?\d{4}-\d{2}-\d{2}"?$', cff, re.M)

    notice = (_REPO / "NOTICE").read_text()
    assert "https://github.com/openmaterials-ai/openmaterials-ai" in notice
    assert "https://github.com/openmaterials-ai/openmaterials)" not in notice
