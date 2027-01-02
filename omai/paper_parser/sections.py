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
- Evidence-backed attribution: attributes ``recommended_code`` ONLY when an
  affirmative section-local production phrase directly bound to a compatible
  public code (around locally verified claim quotes or the opening sentence of
  a section-local figure caption, excluding negation, comparison, and
  literature-citation contexts) unambiguously identifies a single public code.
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

from .figures import Caption, find_captions
from .validate import quote_verified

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
    r"([A-Z][A-Za-z0-9 ,:/()'&-]{2,78})$"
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
_EXCLUDED_SECTION_RE = re.compile(
    r"^(?:contents|table of contents|references|bibliography|acknowledg(?:e)?ments)\b",
    re.IGNORECASE,
)
_TOC_HEADING_RE = re.compile(r"^(?:contents|table of contents)\b", re.IGNORECASE)

# Sentences expressing negation, comparison, or literature citation are excluded
# from affirmative production attribution (fail-closed -> recommended_code None).
_EXCLUSION_CONTEXT_RE = re.compile(
    r"\b(?:not|never|no|without|neither|nor|cannot|can't|didn't|don't|doesn't|"
    r"rather\s+than|instead\s+of|except|"
    r"compar(?:ed|ing|ison)\s+(?:with|to|against)|benchmark(?:ed|ing)?\s+(?:with|against)|"
    r"agreement\s+with|consistent\s+with|different\s+(?:value|result)|"
    r"literature|previous(?:ly)?\s+(?:reported|work|stud(?:y|ies))|"
    r"prior\s+work|reported\s+(?:by|in)|et\s+al\.?|Ref(?:s)?\.)\b",
    re.IGNORECASE,
)
# Direct affirmative production clause linking an action verb and preposition
# to one or more code names within the same clause (never standalone prepositions).
_PRODUCTION_CLAUSE_RE = re.compile(
    r"\b(?:computed|calculated|simulated|performed|obtained|evaluated|predicted|"
    r"modeled|modelled|solved|executed|generated|implemented|run)\b"
    r"[^.;]{0,60}?\b(?:using|with|via|by|in|from)\b[^.;]{0,45}",
    re.IGNORECASE,
)
_CODE_NOUN_SUFFIX_RE = r"(?:\s+[A-Za-z0-9_-]+){0,2}\s+(?:calculations?|simulations?)\b"
_SENTENCE_SPLIT_RE = re.compile(
    r"(?<!\bFig)(?<!\bEq)(?<!\bRef)(?<!\bRefs)(?<!\bvs)(?<!\bal)(?<!\be\.g)(?<!\bi\.e)"
    r"(?<=[.!?])\s+(?=[A-Za-z0-9(\[])"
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
    code_patterns: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...]
    code_names: dict[str, str]


@functools.lru_cache(maxsize=1)
def _packaged_map() -> _PackagedMap:
    """Build graph, public code-to-node associations, and code mention regexes
    exclusively from packaged OMAI modules (no docs/data/ required)."""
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
    patterns: list[tuple[str, re.Pattern[str], re.Pattern[str]]] = []
    for key in sorted(public_codes):
        credit = CODE_CREDITS.get(key) or {}
        display = str(credit.get("name") or key)
        code_names[key] = display
        reg_entry = reg_codes.get(key) or {}
        aliases = [str(a) for a in (reg_entry.get("aliases") or []) if isinstance(a, str) and a.strip()]
        tokens = sorted({key, display, *aliases}, key=len, reverse=True)
        usable = [t for t in tokens if len(t) >= 3]
        if not usable:
            continue
        alts = "|".join(re.escape(t) for t in usable)
        token_rx = re.compile(rf"(?<![A-Za-z0-9_-])(?:{alts})(?![A-Za-z0-9_-])", re.IGNORECASE)
        noun_rx = re.compile(
            rf"(?<![A-Za-z0-9_-])(?:{alts})(?![A-Za-z0-9_-]){_CODE_NOUN_SUFFIX_RE}",
            re.IGNORECASE,
        )
        patterns.append((key, token_rx, noun_rx))

    return _PackagedMap(
        nodes_by_id=nodes_by_id,
        incoming_edges=incoming_edges,
        public_codes=public_codes,
        exact_node_codes={k: frozenset(v) for k, v in exact_map.items()},
        base_var_codes={k: frozenset(v) for k, v in base_map.items()},
        code_patterns=tuple(patterns),
        code_names=code_names,
    )


def _match_heading(line: str) -> str | None:
    """Return clean section heading title if LINE is a natural section heading."""
    s = line.strip()
    if not s or len(s) > 90 or "=" in s or "()" in s:
        return None
    if _CAPTION_LINE_RE.match(s) or _TOC_DOT_LEADER_RE.search(s):
        return None
    if _NAMED_HEADING_RE.match(s):
        return re.sub(r"^#{1,4}\s+", "", s).rstrip(":").strip()
    if s.endswith((".", ",", ";", ":")):
        return None
    if _TOC_TRAILING_PAGE_RE.search(s):
        return None
    m = _NUMBERED_HEADING_RE.match(s)
    if m:
        title = m.group(1).strip()
        if sum(ch.isdigit() for ch in title) > len(title) // 3:
            return None
        return re.sub(r"^#{1,4}\s+", "", s).strip()
    return None


def split_sections(pages: Sequence[str]) -> list[SectionSpan]:
    """Split extracted 1-indexed pages into natural sections using academic or
    numbered headings, excluding contents/references blocks, with a deterministic
    page-grouped fallback."""
    if not pages:
        return []

    spans: list[dict] = []
    cur: dict | None = None
    saw_heading = False
    in_toc = False

    for page_no, page_text in enumerate(pages, start=1):
        lines = (page_text or "").splitlines()
        for raw_line in lines:
            heading = _match_heading(raw_line)
            if heading is not None:
                if _TOC_HEADING_RE.match(heading):
                    in_toc = True
                    saw_heading = True
                    if cur is not None:
                        spans.append(cur)
                    cur = {"title": heading, "page_lines": {page_no: [raw_line]}}
                    continue
                if in_toc:
                    # Leave a Contents block on the first genuine non-TOC heading.
                    in_toc = False
                saw_heading = True
                if cur is not None:
                    spans.append(cur)
                cur = {"title": heading, "page_lines": {page_no: [raw_line]}}
            else:
                if cur is None:
                    cur = {"title": "Preamble", "page_lines": {}}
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
        page_texts = {
            p: "\n".join(ls).strip()
            for p, ls in sorted(raw["page_lines"].items())
        }
        full = "\n".join(t for t in page_texts.values() if t).strip()
        if not full and raw["title"] == "Preamble":
            continue
        if _EXCLUDED_SECTION_RE.match(raw["title"]):
            continue
        result.append(SectionSpan(
            index=len(result),
            title=raw["title"],
            pages=tuple(sorted(page_texts)),
            page_texts=page_texts,
            text=full,
        ))
    if not result:
        return [SectionSpan(
            index=0,
            title="Document",
            pages=tuple(range(1, len(pages) + 1)),
            page_texts={i: p or "" for i, p in enumerate(pages, start=1)},
            text="\n".join(pages),
        )]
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


def _caption_opening_sentence(caption_text: str) -> str:
    """Extract only the opening sentence of a figure caption (bounded <= 240
    chars, stopping at blank lines, headings, or the first sentence break)."""
    kept_lines: list[str] = []
    for raw_line in caption_text.splitlines():
        if not raw_line.strip():
            if kept_lines:
                break
            continue
        if kept_lines and _match_heading(raw_line) is not None:
            break
        kept_lines.append(raw_line.strip())
    flat = re.sub(r"\s+", " ", " ".join(kept_lines)).strip()
    if not flat:
        return ""
    parts = _SENTENCE_SPLIT_RE.split(flat, maxsplit=1)
    head = parts[0] if parts else flat
    return head[:240].strip()


def _extract_section_captions(section: SectionSpan) -> list[Caption]:
    """Extract figure captions strictly inside SECTION's own page slices so a
    caption can never bleed across a subsequent section heading."""
    out: list[Caption] = []
    for page_no, page_slice in sorted(section.page_texts.items()):
        if not page_slice:
            continue
        for cap in find_captions([page_slice]):
            out.append(Caption(cap.figure, page_no, cap.text))
    return out


def _claim_evidence_pairs(claim: dict) -> list[tuple[tuple[int, ...], str]]:
    """Return paired (pages, quote) evidence entries for CLAIM, preserving the
    exact page-to-quote binding across duplicate collapse."""
    pairs: list[tuple[tuple[int, ...], str]] = []
    seen: set[tuple[tuple[int, ...], str]] = set()

    def _add(pages_val, quote_val) -> None:
        q = quote_val.strip() if isinstance(quote_val, str) else ""
        if not q:
            return
        ps = tuple(sorted({p for p in (pages_val or []) if isinstance(p, int)}))
        key = (ps, q)
        if key not in seen:
            seen.add(key)
            pairs.append(key)

    _add(claim.get("pages"), claim.get("quote"))
    for ev in claim.get("merged_evidence") or []:
        if isinstance(ev, dict):
            _add(ev.get("pages"), ev.get("quote"))
    return pairs


def _assign_claim_sections(
    sections: Sequence[SectionSpan],
    claim: dict,
) -> dict[int, list[str]]:
    """Match a finalized eligible claim to owning section index(es), returning
    ``{section_index: [verified_quotes]}``.

    Every assignment requires local ``validate.quote_verified`` confirmation
    inside the section (including on single-section pages), using paired
    (pages, quote) evidence so duplicate collapse never cross-pollinates
    unrelated sections.
    """
    matched: dict[int, list[str]] = {}

    def _record(sec_idx: int, quote: str) -> None:
        qs = matched.setdefault(sec_idx, [])
        if quote not in qs:
            qs.append(quote)

    for ev_pages, ev_quote in _claim_evidence_pairs(claim):
        if ev_pages:
            for page_no in ev_pages:
                cands = [s for s in sections if page_no in s.page_texts]
                if not cands:
                    continue
                hit_slice = False
                for sec in cands:
                    if quote_verified(ev_quote, sec.page_texts[page_no]):
                        _record(sec.index, ev_quote)
                        hit_slice = True
                if not hit_slice:
                    # Handle quotes wrapped across a page break within an owning section.
                    for sec in cands:
                        if quote_verified(ev_quote, sec.text):
                            _record(sec.index, ev_quote)
        else:
            # Offline text fixture without page numbers: match quote locally.
            for sec in sections:
                if quote_verified(ev_quote, sec.text):
                    _record(sec.index, ev_quote)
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


def _evidence_sentences(
    section: SectionSpan,
    sec_quotes: Sequence[str],
    sec_captions: Sequence[Caption],
) -> list[str]:
    """Collect bounded section-local sentences anchored to locally verified
    claim quotes (using ``validate.quote_verified``) and section-local figure
    caption opening sentences."""
    flat = re.sub(r"\s+", " ", section.text).strip()
    sentences = _SENTENCE_SPLIT_RE.split(flat) if flat else []

    chosen_idx: set[int] = set()
    for quote in sec_quotes:
        found = False
        for idx, sent in enumerate(sentences):
            if quote_verified(quote, sent):
                found = True
                chosen_idx.add(idx)
                if idx > 0:
                    chosen_idx.add(idx - 1)
                if idx + 1 < len(sentences):
                    chosen_idx.add(idx + 1)
        if not found:
            # Handle a quote spanning two adjacent sentences.
            for idx in range(len(sentences) - 1):
                if quote_verified(quote, sentences[idx] + " " + sentences[idx + 1]):
                    chosen_idx.add(idx)
                    chosen_idx.add(idx + 1)

    evidence = [sentences[i] for i in sorted(chosen_idx)]
    for cap in sec_captions:
        opening = _caption_opening_sentence(cap.text)
        if opening:
            evidence.append(opening)
    return evidence


def _attribute_recommended_code(
    section: SectionSpan,
    sec_quotes: Sequence[str],
    sec_captions: Sequence[Caption],
    compatible_ids: frozenset[str],
) -> tuple[str | None, str]:
    """Attribute recommended_code ONLY when affirmative section-local production
    phrasing directly bound to a compatible public code unambiguously identifies
    a single code. Fails closed to ``None`` whenever uncertain."""
    if not compatible_ids:
        return None, "unattributed"
    pmap = _packaged_map()
    evidence = _evidence_sentences(section, sec_quotes, sec_captions)
    attributed: set[str] = set()
    for sent in evidence:
        if _EXCLUSION_CONTEXT_RE.search(sent):
            continue
        clauses = [m.group(0) for m in _PRODUCTION_CLAUSE_RE.finditer(sent)]
        for code_id, token_rx, noun_rx in pmap.code_patterns:
            if code_id not in compatible_ids:
                continue
            if any(token_rx.search(cl) for cl in clauses) or noun_rx.search(sent):
                attributed.add(code_id)
    if len(attributed) == 1:
        return next(iter(attributed)), "attributed"
    if len(attributed) > 1:
        return None, "ambiguous"
    return None, "unattributed"


def build_sections_offline(
    pages: Sequence[str],
    claims: Sequence[dict],
) -> list[dict]:
    """Pure offline entry point: split ``pages`` into natural sections, extract
    section-local captions, attach finalized eligible value claims via local
    ``quote_verified`` matching, build a bounded (<= 8-node) 1-hop OMAI subgraph
    per section, and resolve compatible + recommended public codes."""
    sections = split_sections(pages)
    if not sections:
        return []
    claims_by_sec: dict[int, list[dict]] = {s.index: [] for s in sections}
    quotes_by_sec: dict[int, list[str]] = {s.index: [] for s in sections}
    for claim in claims:
        if not is_eligible_value_claim(claim):
            continue
        for sec_idx, matched_quotes in _assign_claim_sections(sections, claim).items():
            claims_by_sec[sec_idx].append(claim)
            for q in matched_quotes:
                if q not in quotes_by_sec[sec_idx]:
                    quotes_by_sec[sec_idx].append(q)

    out: list[dict] = []
    for sec in sections:
        sec_claims = claims_by_sec[sec.index]
        sec_quotes = quotes_by_sec[sec.index]
        sec_captions = _extract_section_captions(sec)
        target_nodes = sorted({
            str(c["node_id"]).strip()
            for c in sec_claims
            if isinstance(c.get("node_id"), str) and c["node_id"].strip()
        })
        subgraph = build_section_subgraph(target_nodes, max_nodes=MAX_SUBGRAPH_NODES)
        compatible = _compatible_public_codes(target_nodes)
        compat_ids = frozenset(c["id"] for c in compatible)
        rec_code, status = _attribute_recommended_code(sec, sec_quotes, sec_captions, compat_ids)
        alternatives = [c for c in compatible if c["id"] != rec_code]
        out.append({
            "index": sec.index,
            "title": sec.title,
            "pages": list(sec.pages),
            "figures": [
                {
                    "figure": cap.figure,
                    "pdf_page": cap.pdf_page,
                    "opening": _caption_opening_sentence(cap.text),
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
