"""Deterministic offline section splitting, bounded OMAI subgraph construction,
and public compatible-code resolution for parsed papers.

Contract:
- Pure and offline: zero network/LLM calls, zero repository writes, and zero
  required documentation assets (reads only packaged OMAI domain builders,
  ``space_specs``, ``evidence.REGISTRY``, ``snapshots.public``, and
  ``CODE_CREDITS`` so it works identically from an installed wheel).
- Respects existing proposal gates: derives section targets strictly from
  finalized eligible value claims (excluding conditions, unmapped claims,
  validation failures, and review-killed claims).
- Public-code allowlist: includes ONLY codes positively registered in
  ``omai/data/registry.json`` with public membership (``snapshots.public``).
- Evidence-backed attribution: preserves contiguous cited-page locality with
  consistent whitespace-free uniqueness, keeps captions strictly page-local,
  checks physical page-edge completeness (raw and caption-stripped, rejecting
  unfinished captions and abbreviation endings), and attributes
  ``recommended_code`` ONLY when:
  1. a direct value-to-code affirmative past-participle production phrase
     matches at the identical whitespace-free offset in BOTH the verified
     claim quote and its verified span inside the complete enclosing source
     sentence (preserving token boundaries and suffix exclusions),
  2. neither quote nor enclosing sentence contains negation, measurement,
     hypothetical, comparison, or citation context, and
  3. no second registered public code ID (including short IDs such as ``qe``)
     appears anywhere in the union of quote and enclosing sentence mentions
     (ambiguity resolved across all public codes before compatibility
     filtering).
  Otherwise returns ``recommended_code: None``.
"""
from __future__ import annotations

from dataclasses import dataclass
import functools
import json
import re
from typing import Sequence

from omai.cross_code import _base_var
from omai.evidence import REGISTRY
from omai.representation.credits import CODE_CREDITS
from omai.snapshots import public as _is_public_code

from .figures import _CAPTION, Caption, find_captions
from .validate import normalize_quote, quote_verified

MAX_SUBGRAPH_NODES = 8

# Standard academic section headings (case-insensitive, optional leading numbering).
_NAMED_HEADINGS = (
    "abstract",
    "contents",
    "table of contents",
    "introduction",
    "background",
    "theory",
    "theoretical framework",
    "methods",
    "methodology",
    "computational methods",
    "computational details",
    "simulation details",
    "simulation methodology",
    "modeling",
    "experimental",
    "experimental methods",
    "results",
    "discussion",
    "results and discussion",
    "validation",
    "benchmarks",
    "benchmark",
    "conclusions",
    "conclusion",
    "summary",
    "summary and conclusions",
    "appendix",
    "appendices",
    "supporting information",
    "acknowledgments",
    "acknowledgements",
    "references",
    "bibliography",
)
_NAMED_HEADING_RE = re.compile(
    r"^(?:#{1,4}\s+)?(?:(?:[IVXLCDM]+|\d+(?:\.\d+)*|[A-Z](?:\.\d+)?)[.)]?\s+)?"
    r"(" + "|".join(re.escape(h) for h in _NAMED_HEADINGS) + r")(?:\s*[:])?\s*$",
    re.IGNORECASE,
)
_NUMBERED_HEADING_RE = re.compile(
    r"^(?:(?:#{1,4}\s+)|(?:(?:[IVXLCDM]{1,5}\.|[1-9]\d?(?:\.\d+)*\.?|[A-Z]\.\d+\.?)\s+))"
    r"([A-Z][A-Za-z0-9 ,:/()'&-]{2,64})$"
)
_CAPTION_LINE_RE = re.compile(
    r"^\s*(?:FIG\.?|Fig\.?|FIGURE|Figure|TABLE|Table|EXTENDED\s+DATA)\s*[S]?\d",
)
_TOC_DOT_LEADER_RE = re.compile(r"(?:\.\s*){3,}")
_TOC_TRAILING_PAGE_RE = re.compile(
    r"\b(?!(?:part|phase|step|stage|version)\s+\d+$)"
    r"([A-Za-z][A-Za-z0-9)'-]*)\s+(\d{1,4})\s*$",
    re.IGNORECASE,
)
_DANGLING_PROSE_END_RE = re.compile(
    r"\b(?:by|to|of|the|a|an|in|on|for|with|and|or|from|that|which|as)\s*$",
    re.IGNORECASE,
)
_EXCLUDED_HEADING_NAMES = frozenset({
    "contents",
    "table of contents",
    "references",
    "bibliography",
    "acknowledgments",
    "acknowledgements",
})

# Sentences expressing negation, hypotheticals/future work, comparison, or
# literature citation are excluded from affirmative attribution (fail-closed).
_EXCLUSION_CONTEXT_RE = re.compile(
    r"(?:\b(?:not|never|no|without|neither|nor|cannot|can't|didn't|don't|doesn't|"
    r"rather\s+than|instead\s+of|except|"
    r"could|would|should|may|might|will|shall|can|plan(?:ned|ning)?|future|hypothetical|"
    r"compar(?:ed|ing|ison)\s+(?:with|to|against)|benchmark(?:ed|ing)?\s+(?:with|against)|"
    r"agreement\s+with|consistent\s+with|different\s+(?:value|result)|"
    r"literature|previous(?:ly)?\s+(?:reported|work|stud(?:y|ies))|"
    r"prior\s+work|reported\s+(?:by|in))\b"
    r"|\bet\s+al\.(?!\w)|\bRefs?\.(?!\w))",
    re.IGNORECASE,
)
_MEASUREMENT_CLAUSE_RE = re.compile(
    r"\b(?:measured|experimental(?:ly)?|observed)\b",
    re.IGNORECASE,
)
_PROD_VERB = (
    r"(?:computed|calculated|simulated|performed|obtained|evaluated|predicted|"
    r"modeled|modelled|solved|executed|generated|implemented)"
)
_PREP = r"(?:using|with|via|by|in|from)"
# Structural physical-unit grammar (never matches free prose like "and Ge"):
# 1. Parenthesized denominator: w/(m k), mw/(m^2 k), j/(mol k)
# 2. Slash-space kelvin unit: w/m k, j/mol k
# 3. No-space compound unit: ms/cm, w/m*k, wm-1k-1, ev/atom, g/cm3, cm-1
# 4. Short single-token unit (1-4 ASCII letters, excluding common English words): ev, mev, gpa, thz, k, v, mm, nm
_NON_UNIT_SHORT_WORDS = (
    r"and|or|the|for|with|was|were|is|are|not|but|by|in|to|of|at|as|from|via|"
    r"that|this|its|our|all|has|had|have|also|both|each|than|then|when|into|over"
)
_STRUCTURAL_UNIT = (
    r"(?:"
    r"[a-z]{1,4}/\([a-z0-9^·*_-]{1,6}(?:\s+[a-z0-9^·*_-]{1,6})?\)"
    r"|[a-z]{1,4}/[a-z0-9^·*_-]{1,4}\s+k\b"
    r"|[a-z]{1,4}(?:[/*·^-][a-z0-9^()°µ_-]+)+"
    rf"|(?!(?:{_NON_UNIT_SHORT_WORDS})\b)[a-z]{{1,4}}\b"
    r")"
)
_NUM_TOKEN_RE = re.compile(
    r"(?<![a-z0-9.,_^+-])\d+(?:,\d{3})*(?:\.\d+)?(?!(?:\.\d|\d|,\d))",
    re.IGNORECASE,
)
_AMBIGUOUS_COMMA_NUM_RE = re.compile(r"\d,\s+\d")
_SENTENCE_SPLIT_RE = re.compile(
    r"(?<=[.!?])(?<!\bet al\.)(?<!\bFig\.)(?<!\bEq\.)(?<!\bRef\.)(?<!\bRefs\.)"
    r"(?<!\bvs\.)(?<!\be\.g\.)(?<!\bi\.e\.)\s+(?=[^\s)\]}.,;:])",
    re.IGNORECASE,
)
_SENTENCE_TERMINAL_RE = re.compile(r"[.!?][\"'\)\]]*\s*$")
_ABBREV_END_RE = re.compile(
    r"(?:\bet\s+al|\bfigs?|\beqs?|\brefs?|\bvs|\be\.g|\bi\.e|\bdr|\bprof|\bsec|\btab|\bno)\.\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SectionSpan:
    """One natural section carved from extracted PDF pages."""
    index: int
    title: str
    pages: tuple[int, ...]
    page_texts: dict[int, str]
    text: str


@dataclass(frozen=True)
class _PackagedMap:
    nodes_by_id: dict[str, dict]
    incoming_edges: dict[str, tuple[tuple[str, str, str], ...]]
    public_codes: frozenset[str]
    exact_node_codes: dict[str, frozenset[str]]
    base_var_codes: dict[str, frozenset[str]]
    token_to_codes: dict[str, frozenset[str]]
    code_mention_re: re.Pattern[str] | None
    code_tok_pattern: str | None
    production_re: re.Pattern[str] | None
    code_names: dict[str, str]


@functools.lru_cache(maxsize=1)
def _packaged_map() -> _PackagedMap:
    """Build graph, public code-to-node associations, and strict code-bound
    production regexes exclusively from packaged OMAI modules."""
    from omai.map_data import DOMAINS, build_graph_dict, space_specs

    graph = build_graph_dict(DOMAINS)
    nodes_by_id = {n["id"]: n for n in graph["nodes"]}
    incoming: dict[str, list[tuple[str, str, str]]] = {}
    for link in graph["links"]:
        src, tgt, op = link["source"], link["target"], link.get("op") or ""
        if src in nodes_by_id and tgt in nodes_by_id:
            incoming.setdefault(tgt, []).append((src, tgt, op))
    incoming_edges = {
        tgt: tuple(sorted(set(edges), key=lambda e: (e[0], e[2])))
        for tgt, edges in incoming.items()
    }

    reg_raw = json.loads(REGISTRY.read_text(encoding="utf-8"))
    reg_codes = reg_raw.get("code") or {}
    public_codes = frozenset(
        key for key, entry in reg_codes.items()
        if isinstance(entry, dict) and _is_public_code(entry)
    )

    exact_map: dict[str, set[str]] = {}
    base_map: dict[str, set[str]] = {}
    for spec in space_specs(DOMAINS):
        rep = spec.representation_name
        if rep not in public_codes:
            continue
        node_id = spec.space.name
        exact_map.setdefault(node_id, set()).add(rep)
        base_map.setdefault(_base_var(node_id), set()).add(rep)

    code_names: dict[str, str] = {}
    token_to_codes_mut: dict[str, set[str]] = {}
    for key in sorted(public_codes):
        credit = CODE_CREDITS.get(key) or {}
        display = str(credit.get("name") or key)
        code_names[key] = display
        # Always include every registered public code ID regardless of length
        # (e.g. "qe"), plus display names and aliases of length >= 3.
        norm_key = normalize_quote(key)
        if norm_key:
            token_to_codes_mut.setdefault(norm_key, set()).add(key)
        reg_entry = reg_codes.get(key) or {}
        aliases = [str(a) for a in (reg_entry.get("aliases") or []) if isinstance(a, str) and a.strip()]
        for tok in {display, *aliases}:
            norm_tok = normalize_quote(tok)
            if len(norm_tok) >= 3:
                token_to_codes_mut.setdefault(norm_tok, set()).add(key)

    sorted_tokens = sorted(token_to_codes_mut, key=len, reverse=True)
    if sorted_tokens:
        alts = "|".join(re.escape(t) for t in sorted_tokens)
        bare_tok = rf"(?<![A-Za-z0-9_-])(?:{alts})(?![A-Za-z0-9_-])"
        code_tok = (
            rf"{bare_tok}"
            r"(?!\s+(?:inputs?|files?|formats?|outputs?|scripts?|benchmarks?)\b)"
        )
        code_mention_re = re.compile(bare_tok, re.IGNORECASE)
        production_re = re.compile(
            rf"\b{_PROD_VERB}\s+{_PREP}\s+(?:the\s+)?(?P<code>{code_tok})",
            re.IGNORECASE,
        )
    else:
        code_mention_re = None
        code_tok = None
        production_re = None

    return _PackagedMap(
        nodes_by_id=nodes_by_id,
        incoming_edges=incoming_edges,
        public_codes=public_codes,
        exact_node_codes={k: frozenset(v) for k, v in exact_map.items()},
        base_var_codes={k: frozenset(v) for k, v in base_map.items()},
        token_to_codes={k: frozenset(v) for k, v in token_to_codes_mut.items()},
        code_mention_re=code_mention_re,
        code_tok_pattern=code_tok,
        production_re=production_re,
        code_names=code_names,
    )


def _match_heading(line: str) -> tuple[str, bool] | None:
    """Return ``(title, is_excluded)`` if LINE is a natural section heading."""
    s = line.strip()
    if not s or len(s) > 90 or "=" in s or "()" in s:
        return None
    if _CAPTION_LINE_RE.match(s) or _TOC_DOT_LEADER_RE.search(s):
        return None
    m_named = _NAMED_HEADING_RE.match(s)
    if m_named:
        title = re.sub(r"^#{1,4}\s+", "", s).rstrip(":").strip()
        excluded = m_named.group(1).strip().lower() in _EXCLUDED_HEADING_NAMES
        return title, excluded
    if len(s) > 68 or s.endswith((".", ",", ";", ":", "-")):
        return None
    if _TOC_TRAILING_PAGE_RE.search(s) or _DANGLING_PROSE_END_RE.search(s):
        return None
    m_num = _NUMBERED_HEADING_RE.match(s)
    if m_num:
        title_body = m_num.group(1).strip()
        if sum(ch.isdigit() for ch in title_body) > len(title_body) // 3:
            return None
        return re.sub(r"^#{1,4}\s+", "", s).strip(), False
    return None


def split_sections(pages: Sequence[str]) -> list[SectionSpan]:
    """Split extracted 1-indexed pages into natural sections using academic or
    numbered headings, excluding contents/references blocks, with a deterministic
    page-grouped fallback when no headings exist."""
    if not pages:
        return []

    spans: list[dict] = []
    cur: dict | None = None
    saw_heading = False

    for page_no, page_text in enumerate(pages, start=1):
        lines = (page_text or "").splitlines()
        for raw_line in lines:
            matched = _match_heading(raw_line)
            if matched is not None:
                title, excluded = matched
                saw_heading = True
                if cur is not None:
                    spans.append(cur)
                cur = {"title": title, "excluded": excluded, "page_lines": {page_no: [raw_line]}}
            else:
                if cur is None:
                    cur = {"title": "Preamble", "excluded": False, "page_lines": {}}
                cur["page_lines"].setdefault(page_no, []).append(raw_line)
        if cur is not None and page_no not in cur["page_lines"]:
            cur["page_lines"][page_no] = []

    if cur is not None:
        spans.append(cur)

    if not saw_heading:
        out: list[SectionSpan] = []
        for idx, page_text in enumerate(pages, start=1):
            title = "Document" if len(pages) == 1 else f"Page {idx}"
            out.append(SectionSpan(
                index=idx - 1,
                title=title,
                pages=(idx,),
                page_texts={idx: page_text or ""},
                text=page_text or "",
            ))
        return out

    result: list[SectionSpan] = []
    for raw in spans:
        if raw["excluded"]:
            continue
        page_texts = {
            p: "\n".join(ls).strip()
            for p, ls in sorted(raw["page_lines"].items())
        }
        full = "\n".join(t for t in page_texts.values() if t).strip()
        if not full and raw["title"] == "Preamble":
            continue
        result.append(SectionSpan(
            index=len(result),
            title=raw["title"],
            pages=tuple(sorted(page_texts)),
            page_texts=page_texts,
            text=full,
        ))
    return result


def is_eligible_value_claim(claim: dict) -> bool:
    """Exact eligibility gate mirroring propose._claim_lineage: excludes input
    conditions, unmapped claims, validation kills, and review-killed claims."""
    if not isinstance(claim, dict):
        return False
    if claim.get("kind") == "condition":
        return False
    validation = claim.get("validation") or {}
    if not validation.get("survives"):
        return False
    review = claim.get("review") or {}
    if review.get("verdict") == "killed":
        return False
    node_id = claim.get("node_id")
    return isinstance(node_id, str) and bool(node_id.strip())


def _prepare_for_sentence_split(text: str) -> str:
    """Dehyphenate line breaks and collapse whitespace identically to
    ``validate.normalize_quote`` (preserving case for display) so wrapped words
    like ``conduc-\\ntivity`` and ``et\\nal.`` stay intact before splitting."""
    return re.sub(r"\s+", " ", re.sub(r"-\s*\n\s*", "", text)).strip()


def _has_genuine_sentence_end(text: str) -> bool:
    """True iff TEXT ends with sentence-terminal punctuation and NOT an
    abbreviation period such as ``et al.`` or ``Ref.``."""
    s = text.strip()
    return bool(s) and bool(_SENTENCE_TERMINAL_RE.search(s)) and not bool(_ABBREV_END_RE.search(s))


def _caption_opening_full(caption_text: str) -> str:
    """Extract the complete, untruncated opening sentence of a figure caption
    (stopping at blank lines, headings, or the first Unicode sentence break)."""
    kept_lines: list[str] = []
    for raw_line in caption_text.splitlines():
        if not raw_line.strip():
            if kept_lines:
                break
            continue
        if kept_lines and _match_heading(raw_line) is not None:
            break
        kept_lines.append(raw_line.strip())
    prepared = _prepare_for_sentence_split("\n".join(kept_lines))
    if not prepared:
        return ""
    parts = _SENTENCE_SPLIT_RE.split(prepared, maxsplit=1)
    return (parts[0] if parts else prepared).strip()


def _caption_opening_display(caption_text: str) -> str:
    """Display-clipped (<= 240 chars) caption opening for output metadata only."""
    return _caption_opening_full(caption_text)[:240].strip()


def _extract_section_captions(section: SectionSpan) -> list[Caption]:
    """Extract figure captions strictly inside SECTION's own page slices so a
    caption can never bleed across a subsequent section heading or page."""
    out: list[Caption] = []
    for page_no, page_slice in sorted(section.page_texts.items()):
        if not page_slice:
            continue
        for cap in find_captions([page_slice]):
            out.append(Caption(cap.figure, page_no, cap.text))
    return out


def _contiguous_runs(pages: Sequence[int]) -> list[tuple[int, ...]]:
    """Group sorted unique page numbers into maximal contiguous runs (never
    manufacturing adjacency across uncited pages like [1, 3])."""
    if not pages:
        return []
    runs: list[list[int]] = [[pages[0]]]
    for p in pages[1:]:
        if p == runs[-1][-1] + 1:
            runs[-1].append(p)
        else:
            runs.append([p])
    return [tuple(r) for r in runs]


def _quote_occurrences(quote: str, text: str) -> int:
    """Count occurrences using the whitespace-free normalized representation
    consistently so exact and dropped-space matches never suppress each other."""
    ns = normalize_quote(quote).replace(" ", "")
    if not ns:
        return 0
    nt = normalize_quote(text).replace(" ", "")
    return nt.count(ns)


def _claim_evidence_entries(claim: dict) -> list[tuple[tuple[int, ...], str, str | None]]:
    """Return paired ``(pages, quote, value_text)`` evidence entries for CLAIM,
    preserving each collapsed finding's original printed ``value_text``."""
    entries: list[tuple[tuple[int, ...], str, str | None]] = []
    seen: set[tuple[tuple[int, ...], str, str | None]] = set()
    claim_val = claim.get("value_text")
    default_vt = claim_val.strip() if isinstance(claim_val, str) and claim_val.strip() else None

    def _add(pages_val, quote_val, val_text) -> None:
        q = quote_val.strip() if isinstance(quote_val, str) else ""
        if not q:
            return
        ps = tuple(sorted({p for p in (pages_val or []) if isinstance(p, int)}))
        vt = val_text.strip() if isinstance(val_text, str) and val_text.strip() else None
        key = (ps, q, vt)
        if key not in seen:
            seen.add(key)
            entries.append(key)

    _add(claim.get("pages"), claim.get("quote"), default_vt)
    for ev in claim.get("merged_evidence") or []:
        if isinstance(ev, dict):
            ev_vt = ev.get("value_text") if "value_text" in ev else default_vt
            _add(ev.get("pages"), ev.get("quote"), ev_vt)
    return entries


def _assign_claim_sections(
    sections: Sequence[SectionSpan],
    claim: dict,
) -> dict[int, list[tuple[tuple[int, ...], str, str | None]]]:
    """Match a finalized eligible claim to owning section index(es), returning
    ``{section_index: [(cited_run_pages, verified_quote, value_text), ...]}``.

    Evaluates complete maximal contiguous cited runs (never shortcutting on a
    single page while hiding competing cross-page occurrences, and never
    joining non-contiguous pages like [1, 3]) and rejects ambiguous
    cross-section or multi-run matches.
    """
    matched: dict[int, list[tuple[tuple[int, ...], str, str | None]]] = {}

    for ev_pages, ev_quote, ev_val in _claim_evidence_entries(claim):
        hits: list[tuple[int, tuple[int, ...]]] = []
        ambiguous = False
        if ev_pages:
            for sec in sections:
                present = sorted(p for p in ev_pages if p in sec.page_texts)
                if not present:
                    continue
                run_hits: list[tuple[int, ...]] = []
                for run in _contiguous_runs(present):
                    run_text = "\n".join(sec.page_texts[p] for p in run)
                    if quote_verified(ev_quote, run_text):
                        run_hits.append(run)
                if len(run_hits) == 1:
                    hits.append((sec.index, run_hits[0]))
                elif len(run_hits) > 1:
                    ambiguous = True
                    break
        else:
            for sec in sections:
                if quote_verified(ev_quote, sec.text):
                    hits.append((sec.index, sec.pages))

        if not ambiguous and len(hits) == 1:
            sec_idx, run_pages = hits[0]
            entries = matched.setdefault(sec_idx, [])
            item = (run_pages, ev_quote, ev_val)
            if item not in entries:
                entries.append(item)
    return matched


def build_section_subgraph(
    target_nodes: Sequence[str],
    *,
    max_nodes: int = MAX_SUBGRAPH_NODES,
) -> dict:
    """Build a bounded 1-hop OMAI subgraph for a section's eligible target nodes.

    Includes eligible target nodes present in the packaged graph plus their
    immediate direct upstream inputs (1-hop predecessors) up to ``max_nodes``
    (strictly bounded to ``1..MAX_SUBGRAPH_NODES``), emitting only actual graph
    edges from ``build_graph_dict(DOMAINS)``.
    """
    if (
        not isinstance(max_nodes, int)
        or isinstance(max_nodes, bool)
        or not (1 <= max_nodes <= MAX_SUBGRAPH_NODES)
    ):
        raise ValueError(f"max_nodes must be an integer in 1..{MAX_SUBGRAPH_NODES}, got {max_nodes!r}")

    pmap = _packaged_map()
    targets = sorted({n for n in target_nodes if n in pmap.nodes_by_id})
    selected: list[str] = list(targets[:max_nodes])
    selected_set = set(selected)
    target_set = set(targets)

    candidate_inputs: list[str] = []
    seen_inputs: set[str] = set()
    for tgt in targets:
        for src, _t, _op in pmap.incoming_edges.get(tgt, ()):
            if src not in selected_set and src not in seen_inputs:
                seen_inputs.add(src)
                candidate_inputs.append(src)
    candidate_inputs.sort()

    room = max(0, max_nodes - len(selected))
    added_inputs = candidate_inputs[:room]
    truncated_inputs = max(0, len(candidate_inputs) - len(added_inputs))
    selected.extend(added_inputs)
    selected_set = set(selected)

    nodes_out = []
    for nid in selected:
        meta = pmap.nodes_by_id[nid]
        nodes_out.append({
            "id": nid,
            "type": meta.get("type"),
            "symbol": meta.get("symbol"),
            "tier": meta.get("tier"),
            "role": "target" if nid in target_set else "input",
        })

    edges_out = []
    seen_edge_keys: set[tuple[str, str, str]] = set()
    for tgt in selected:
        for src, t, op in pmap.incoming_edges.get(tgt, ()):
            if src in selected_set and t in selected_set:
                key = (src, t, op)
                if key not in seen_edge_keys:
                    seen_edge_keys.add(key)
                    edges_out.append({"source": src, "target": t, "op": op})
    edges_out.sort(key=lambda e: (e["source"], e["target"], e["op"]))

    return {
        "nodes": nodes_out,
        "edges": edges_out,
        "truncated_inputs": truncated_inputs,
    }


def _compatible_public_codes(target_nodes: Sequence[str]) -> list[dict]:
    """Resolve compatible public codes for a section's eligible target nodes via
    packaged space_specs + positive public registry membership."""
    pmap = _packaged_map()
    code_hits: dict[str, dict] = {}
    for nid in sorted(set(target_nodes)):
        exact = pmap.exact_node_codes.get(nid, frozenset())
        base = pmap.base_var_codes.get(_base_var(nid), frozenset())
        for code_id in sorted(exact | base):
            entry = code_hits.setdefault(code_id, {
                "id": code_id,
                "name": pmap.code_names.get(code_id, code_id),
                "match": "base_observable",
                "nodes": set(),
            })
            if code_id in exact:
                entry["match"] = "exact"
            entry["nodes"].add(nid)
    return [
        {
            "id": c["id"],
            "name": c["name"],
            "match": c["match"],
            "nodes": sorted(c["nodes"]),
        }
        for _k, c in sorted(code_hits.items())
    ]


def _split_page_body_and_captions(page_text: str) -> tuple[str, list[str]]:
    """Separate caption paragraphs (bounded strictly within ONE page by blank
    line or next caption marker) from non-caption body prose on that page."""
    lines = page_text.splitlines()
    if lines and _match_heading(lines[0]) is not None:
        text = "\n".join(lines[1:]).strip()
    else:
        text = page_text.strip()
    matches = list(_CAPTION.finditer(text))
    if not matches:
        return text, []
    body_parts: list[str] = []
    cap_bodies: list[str] = []
    cursor = 0
    for idx, m in enumerate(matches):
        if m.start() > cursor:
            body_parts.append(text[cursor:m.start()])
        limit = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        rest = text[m.end():limit]
        blank = re.search(r"\n[ \t]*\n", rest)
        cap_end = m.end() + blank.start() if blank else limit
        cap_bodies.append(text[m.end():cap_end].strip())
        cursor = cap_end
    if cursor < len(text):
        body_parts.append(text[cursor:])
    return "\n\n".join(p.strip() for p in body_parts if p.strip()), cap_bodies


def _page_starts_with_heading(page_text: str) -> bool:
    for line in (page_text or "").splitlines():
        if line.strip():
            return _match_heading(line) is not None
    return False


def _preceding_page_terminated(pages: Sequence[str], page_no: int) -> bool:
    """Check physical page ``page_no - 1`` independently of section slicing.

    Requires BOTH the raw preceding page (catching unfinished captions and
    abbreviation endings like ``et al.``) AND the caption-stripped body prose
    (catching unfinished body negation concealed behind a terminated caption)
    to end with a genuine non-abbreviation sentence terminator.
    """
    if page_no <= 1 or page_no - 2 >= len(pages):
        return True
    prev_raw = (pages[page_no - 2] or "").strip()
    if not prev_raw:
        return True
    if not _has_genuine_sentence_end(_prepare_for_sentence_split(prev_raw)):
        return False
    prev_body, _ = _split_page_body_and_captions(prev_raw)
    if prev_body.strip() and not _has_genuine_sentence_end(_prepare_for_sentence_split(prev_body)):
        return False
    return True


def _locate_complete_enclosing_sentence(
    pages: Sequence[str],
    section: SectionSpan,
    run_pages: tuple[int, ...],
    quote: str,
) -> str | None:
    """Locate the unique, complete enclosing sentence (or page-local untruncated
    caption opening) containing QUOTE inside RUN_PAGES.

    Withholds attribution (``None``) whenever:
    - QUOTE occurs != 1 time (whitespace-free) across the full contiguous run,
    - a caption lacks a genuine non-abbreviation sentence terminator at a page
      edge, or
    - enclosing body prose is incomplete across a leading or trailing physical
      page edge (checked independently of section slicing on both raw and
      caption-stripped preceding pages).
    Never joins captions across pages.
    """
    run_text = "\n".join(section.page_texts[p] for p in run_pages if p in section.page_texts)
    if _quote_occurrences(quote, run_text) != 1:
        return None

    page_bodies: dict[int, str] = {}
    cap_candidates: list[tuple[int, str]] = []
    for p in run_pages:
        body, caps = _split_page_body_and_captions(section.page_texts.get(p, ""))
        page_bodies[p] = body
        for cap_body in caps:
            if _quote_occurrences(quote, cap_body):
                opening = _caption_opening_full(cap_body)
                if _quote_occurrences(quote, opening) == 1:
                    if p < len(pages) and not _has_genuine_sentence_end(opening):
                        return None
                    cap_candidates.append((p, opening))
                else:
                    return None

    if len(cap_candidates) > 1:
        return None
    if len(cap_candidates) == 1:
        return cap_candidates[0][1]

    def _edge_complete(idx: int, total: int, sent: str, first_p: int, last_p: int) -> bool:
        if idx == 0 and first_p > 1 and not _page_starts_with_heading(section.page_texts.get(first_p, "")):
            if not _preceding_page_terminated(pages, first_p):
                return False
        if idx == total - 1 and last_p < len(pages):
            if not _has_genuine_sentence_end(sent):
                return False
        return True

    body_hits: list[str] = []
    for p in run_pages:
        body = page_bodies[p]
        if not body or _quote_occurrences(quote, body) != 1:
            continue
        sents = _SENTENCE_SPLIT_RE.split(_prepare_for_sentence_split(body))
        matched = [(i, s) for i, s in enumerate(sents) if _quote_occurrences(quote, s) == 1]
        if len(matched) != 1:
            return None
        idx, sent = matched[0]
        if not _edge_complete(idx, len(sents), sent, p, p):
            return None
        body_hits.append(sent)

    if len(body_hits) == 1:
        return body_hits[0]
    return None


def _quote_span_in_sentence(norm_quote: str, norm_sent: str) -> tuple[int, int] | None:
    """Return the unique ``(start, end)`` span of NORM_QUOTE inside NORM_SENT
    (handling space-free matching identically to ``validate.quote_verified``)."""
    if not norm_quote or not norm_sent:
        return None
    if norm_sent.count(norm_quote) == 1:
        idx = norm_sent.index(norm_quote)
        return idx, idx + len(norm_quote)
    ns = norm_quote.replace(" ", "")
    if not ns:
        return None
    char_map = [i for i, ch in enumerate(norm_sent) if ch != " "]
    stripped = "".join(norm_sent[i] for i in char_map)
    if stripped.count(ns) != 1:
        return None
    s_idx = stripped.index(ns)
    return char_map[s_idx], char_map[s_idx + len(ns) - 1] + 1


def _direct_value_code_matches(
    text: str,
    *,
    value_text: str | None,
    code_tok_pattern: str,
    token_to_codes: dict[str, frozenset[str]],
    span: tuple[int, int] | None = None,
) -> set[tuple[int, int, str]]:
    """Find direct value-to-code affirmative production matches in TEXT,
    returning ``{(ws_free_rel_start, ws_free_rel_end, code_id)}`` relative to
    SPAN (or start of TEXT).

    When ``value_text`` is provided, binds strictly to that exact numeric token.
    When ``value_text`` is absent, allows fallback ONLY if TEXT (within SPAN)
    contains a single unique numeric token (rejecting ambiguous multi-value
    quotes). Only structural physical units and optional ``is|was|were`` may
    sit between the value and the past-participle production verb.
    """
    sub = text[span[0]:span[1]] if span is not None else text
    base_start = span[0] if span is not None else 0
    base_end = span[1] if span is not None else len(text)

    # Withhold attribution when comma-space numeric sequences (e.g. "1, 145"
    # or "sample 1, 145" or "as 145, 111") make numeric boundaries ambiguous.
    if _AMBIGUOUS_COMMA_NUM_RE.search(sub):
        return set()

    if isinstance(value_text, str) and value_text.strip():
        norm_val = normalize_quote(value_text)
        val_pat = rf"(?<![a-z0-9.,_^+-]){re.escape(norm_val)}(?!(?:\.\d|\d|,\d))"
        # Require a single unambiguous complete occurrence of the claimed value
        # inside the verified quote span (rejects repeated values such as Si
        # conductivity 145 alongside Ge temperature 145 K, and rejects suffixes
        # of grouped numerals such as 1,145).
        if len(re.findall(val_pat, sub, re.IGNORECASE)) != 1:
            return set()
    else:
        nums = _NUM_TOKEN_RE.findall(sub)
        if len(nums) != 1:
            return set()
        val_pat = r"(?<![a-z0-9.,_^+-])\d+(?:,\d{3})*(?:\.\d+)?(?!(?:\.\d|\d|,\d))"

    fwd_re = re.compile(
        rf"{val_pat}(?:\s*{_STRUCTURAL_UNIT})?(?:\s+(?:is|was|were))?"
        rf"\s+\b{_PROD_VERB}\s+{_PREP}\s+(?:the\s+)?(?P<code>{code_tok_pattern})",
        re.IGNORECASE,
    )
    rev_re = re.compile(
        rf"\b{_PROD_VERB}\s+{_PREP}\s+(?:the\s+)?(?P<code>{code_tok_pattern})"
        rf"\s+(?:as|of|=|:|is|was)\s+{val_pat}(?:\s*{_STRUCTURAL_UNIT})?(?=$|[\s.,;:!?)])",
        re.IGNORECASE,
    )

    out: set[tuple[int, int, str]] = set()
    for rx in (fwd_re, rev_re):
        for m in rx.finditer(text):
            if m.start() < base_start or m.end() > base_end:
                continue
            rel_s = len(text[base_start:m.start()].replace(" ", ""))
            rel_e = len(text[base_start:m.end()].replace(" ", ""))
            for cid in token_to_codes.get(m.group("code").lower(), ()):
                out.add((rel_s, rel_e, cid))
    return out


def _attribute_recommended_code(
    pages: Sequence[str],
    section: SectionSpan,
    sec_evidence: Sequence[tuple[tuple[int, ...], str, str | None]],
    compatible_ids: frozenset[str],
) -> tuple[str | None, str]:
    """Attribute recommended_code ONLY when a direct value-to-code affirmative
    production phrase matches at the exact same whitespace-free offset in BOTH
    the verified quote and its verified source span inside the complete
    enclosing sentence, with zero exclusions/measurements and zero other public
    code IDs (union of quote and sentence mentions, checked before
    compatibility filtering)."""
    if not compatible_ids or not sec_evidence:
        return None, "unattributed"
    pmap = _packaged_map()
    if pmap.production_re is None or pmap.code_mention_re is None or pmap.code_tok_pattern is None:
        return None, "unattributed"

    all_attributed: set[str] = set()
    veto_codes: set[str] = set()
    saw_ambiguous = False
    for run_pages, quote, value_text in sec_evidence:
        enclosing = _locate_complete_enclosing_sentence(pages, section, run_pages, quote)
        if not enclosing:
            # Keep wrapped/incomplete quotes ineligible for positive
            # attribution, while recording competing production-code mentions
            # strictly as a veto so pagination cannot silence a conflict.
            norm_q = normalize_quote(quote)
            if (
                norm_q
                and not _EXCLUSION_CONTEXT_RE.search(norm_q)
                and not _MEASUREMENT_CLAUSE_RE.search(norm_q)
                and pmap.production_re.search(norm_q)
            ):
                for m_tok in pmap.code_mention_re.finditer(norm_q):
                    veto_codes.update(pmap.token_to_codes.get(m_tok.group(0).lower(), ()))
            continue
        norm_quote = normalize_quote(quote)
        norm_sent = normalize_quote(enclosing)
        if not norm_quote or not norm_sent:
            continue
        if (
            _EXCLUSION_CONTEXT_RE.search(norm_quote)
            or _EXCLUSION_CONTEXT_RE.search(norm_sent)
            or _MEASUREMENT_CLAUSE_RE.search(norm_quote)
            or _MEASUREMENT_CLAUSE_RE.search(norm_sent)
        ):
            continue

        # Union ALL registered public code ID mentions across BOTH quote and
        # source sentence BEFORE compatibility filtering.
        mentioned: set[str] = set()
        for src in (norm_quote, norm_sent):
            for m_tok in pmap.code_mention_re.finditer(src):
                mentioned.update(pmap.token_to_codes.get(m_tok.group(0).lower(), ()))
        if len(mentioned) > 1:
            if pmap.production_re.search(norm_quote) or pmap.production_re.search(norm_sent):
                saw_ambiguous = True
            continue

        span = _quote_span_in_sentence(norm_quote, norm_sent)
        if span is None:
            continue
        quote_matches = _direct_value_code_matches(
            norm_quote,
            value_text=value_text,
            code_tok_pattern=pmap.code_tok_pattern,
            token_to_codes=pmap.token_to_codes,
        )
        if not quote_matches:
            continue
        sent_matches = _direct_value_code_matches(
            norm_sent,
            value_text=value_text,
            code_tok_pattern=pmap.code_tok_pattern,
            token_to_codes=pmap.token_to_codes,
            span=span,
        )
        for _s, _e, cid in quote_matches & sent_matches:
            all_attributed.add(cid)

    if saw_ambiguous or len(all_attributed) > 1:
        return None, "ambiguous"
    if len(all_attributed) == 1:
        code_id = next(iter(all_attributed))
        if veto_codes - {code_id}:
            return None, "ambiguous"
        if code_id in compatible_ids:
            return code_id, "attributed"
    return None, "unattributed"


def build_sections_offline(
    pages: Sequence[str],
    claims: Sequence[dict],
) -> list[dict]:
    """Pure offline entry point: split ``pages`` into natural sections, extract
    page-local captions, attach finalized eligible value claims via contiguous
    cited-page ``quote_verified`` locality, build a bounded (<= 8-node) 1-hop
    OMAI subgraph per section, and resolve compatible + recommended public codes."""
    sections = split_sections(pages)
    if not sections:
        return []
    claims_by_sec: dict[int, list[dict]] = {s.index: [] for s in sections}
    evidence_by_sec: dict[int, list[tuple[tuple[int, ...], str, str | None]]] = {
        s.index: [] for s in sections
    }
    for claim in claims:
        if not is_eligible_value_claim(claim):
            continue
        for sec_idx, entries in _assign_claim_sections(sections, claim).items():
            claims_by_sec[sec_idx].append(claim)
            for entry in entries:
                if entry not in evidence_by_sec[sec_idx]:
                    evidence_by_sec[sec_idx].append(entry)

    out: list[dict] = []
    for sec in sections:
        sec_claims = claims_by_sec[sec.index]
        sec_evidence = evidence_by_sec[sec.index]
        sec_captions = _extract_section_captions(sec)
        target_nodes = sorted({
            str(c["node_id"]).strip()
            for c in sec_claims
            if isinstance(c.get("node_id"), str) and c["node_id"].strip()
        })
        subgraph = build_section_subgraph(target_nodes, max_nodes=MAX_SUBGRAPH_NODES)
        compatible = _compatible_public_codes(target_nodes)
        compat_ids = frozenset(c["id"] for c in compatible)
        rec_code, status = _attribute_recommended_code(pages, sec, sec_evidence, compat_ids)
        alternatives = [c for c in compatible if c["id"] != rec_code]
        out.append({
            "index": sec.index,
            "title": sec.title,
            "pages": list(sec.pages),
            "figures": [
                {
                    "figure": cap.figure,
                    "pdf_page": cap.pdf_page,
                    "opening": _caption_opening_display(cap.text),
                }
                for cap in sec_captions
            ],
            "claim_indices": sorted({c["index"] for c in sec_claims if "index" in c}),
            "target_nodes": target_nodes,
            "subgraph": subgraph,
            "compatible_codes": compatible,
            "recommended_code": rec_code,
            "attribution_status": status,
            "alternative_codes": alternatives,
        })
    return out
