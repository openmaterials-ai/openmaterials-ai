"""Curated plot bindings catalog (docs/plots/index.html) and guide/codes discoverability."""

from __future__ import annotations

import functools
import http.server
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PLOTS_PAGE = DOCS / "plots" / "index.html"
CODES_PAGE = DOCS / "codes" / "index.html"
GUIDE_PAGE = DOCS / "guide" / "index.html"
PLOT_BINDINGS = json.loads((DOCS / "data" / "plot_bindings.json").read_text(encoding="utf-8"))
CHROME = next((c for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser") if shutil.which(c)), None)


def _extract_inline_script(page_text: str) -> str:
    scripts = re.findall(r"<script>(.*?)</script>", page_text, re.S)
    return max(scripts, key=len)


def test_plots_page_contract_and_shell(tmp_path):
    s = PLOTS_PAGE.read_text(encoding="utf-8")
    assert '<link rel="canonical" href="https://openmaterials.ai/plots/">' in s
    assert "<div data-site-header></div>" in s
    assert "<div data-site-footer></div>" in s
    assert '<link rel="stylesheet" href="../assets/site.css">' in s
    assert '<script src="../assets/site.js"></script>' in s
    assert "assets/fonts/newsreader-latin.woff2" in s
    assert "assets/fonts/jetbrains-mono-latin.woff2" in s
    assert "../data/plot_bindings.json" in s
    assert "<noscript>" in s
    assert chr(0x2014) not in s
    assert "fonts.googleapis" not in s

    node = shutil.which("node")
    if node:
        for name, text in (("plots", s), ("codes", CODES_PAGE.read_text(encoding="utf-8"))):
            probe = tmp_path / f"{name}.js"
            probe.write_text(_extract_inline_script(text), encoding="utf-8")
            subprocess.run([node, "--check", str(probe)], check=True)


def test_every_plot_binding_unit_has_a_display_mapping():
    s = PLOTS_PAGE.read_text(encoding="utf-8")
    units_in_data = set()
    for p in PLOT_BINDINGS["plots"]:
        for key in ("x", "y", "metric"):
            if key in p and p[key].get("unit"):
                units_in_data.add(p[key]["unit"])
    assert len(PLOT_BINDINGS["plots"]) == 24
    for u in sorted(units_in_data):
        assert f"'{u}':" in s, f"missing display unit mapping for {u!r} in docs/plots/index.html"


def test_guide_data_table_lists_plot_bindings():
    g = GUIDE_PAGE.read_text(encoding="utf-8")
    data_sec = g.split('<section class="gsec" id="data">', 1)[1].split("</section>", 1)[0]
    assert 'href="../data/plot_bindings.json"' in data_sec
    assert 'href="../plots/"' in data_sec
    sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://openmaterials.ai/plots/</loc>" in sitemap


@pytest.fixture(scope="module")
def docs_server():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    handler = functools.partial(Quiet, directory=str(DOCS))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_plots_page_renders_all_24_plots_in_chrome(docs_server):
    if not CHROME:
        pytest.skip("Chrome not available")
    proc = subprocess.run(
        [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=10000", "--dump-dom",
         f"{docs_server}/plots/"],
        capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    dom = proc.stdout
    assert "24 of 24 plots" in dom
    for p in PLOT_BINDINGS["plots"]:
        assert f'data-plot="{p["id"]}"' in dom, p["id"]
    for kind in ("sweep", "field", "mode", "band", "parity"):
        assert f'data-kind="{kind}"' in dom, kind
