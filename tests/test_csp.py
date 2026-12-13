"""Guards for openmaterials.ai Content-Security-Policy-Report-Only."""
from __future__ import annotations

from pathlib import Path

from omai.csp import (
    WORKER_INLINE_SCRIPTS,
    audit_html_tree,
    build_csp_policy,
    render_worker_csp_module,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
WORKER_CSP = ROOT / "infra" / "site" / "src" / "csp.js"


def test_docs_have_no_inline_event_handlers_external_scripts_or_js_hrefs():
    audit = audit_html_tree(DOCS)
    assert audit["inline_handlers"] == [], f"inline on*= handlers: {audit['inline_handlers']}"
    assert audit["external_scripts"] == [], f"external scripts: {audit['external_scripts']}"
    assert audit["js_hrefs"] == [], f"javascript: hrefs: {audit['js_hrefs']}"
    assert len(audit["hashes"]) >= len(WORKER_INLINE_SCRIPTS)


def test_worker_csp_module_matches_live_docs_and_safety_rules():
    policy = build_csp_policy(DOCS)
    assert WORKER_CSP.read_text(encoding="utf-8") == render_worker_csp_module(policy)
    directives = {part.split()[0]: part for part in policy.split("; ")}
    assert "'unsafe-inline'" not in directives["script-src"]
    assert "'unsafe-eval'" not in directives["script-src"]
    assert "frame-ancestors" not in directives  # /map/?embed=1 must remain embeddable
    assert directives["object-src"] == "object-src 'none'"
    assert directives["base-uri"] == "base-uri 'self'"
    assert directives["form-action"] == "form-action 'self'"


def test_worker_inline_scripts_are_present_in_worker_sources():
    worker_text = "\n".join(
        (ROOT / "infra" / "site" / "src" / name).read_text(encoding="utf-8")
        for name in ("resolve.js", "shareroute.js", "shortlinks.js")
    )
    for snippet in WORKER_INLINE_SCRIPTS:
        assert snippet in worker_text, f"missing Worker inline script: {snippet!r}"
    assert "location.replace(${" not in worker_text
