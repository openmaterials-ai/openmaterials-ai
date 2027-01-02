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
- Evidence-backed attribution: attributes ``recommended_code`` ONLY when
  affirmative section-local production phrasing (around verified claim quotes
  or the opening sentence of a section's figure caption, excluding comparison
  and literature-citation cues) unambiguously identifies a single compatible
  public code. Otherwise returns ``recommended_code: None``.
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
from .validate import normalize_quote

MAX_SUBGRAPH_NODES = 8

# Standard academic section headings (case-insensitive, optional leading numbering).
_NAMED_HEADINGS = (
    "abstract",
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
    "supporting information",
    "acknowledgments",
    "acknowledgements",
    "references",
    "bibliography",
)
_NAMED_HEADING_RE = re.compile(
    r"^(?:#{1,4}\s+)?(?:(?:[IVXLCDM]+|\d+(?:\.\d+)*|[A-Z])[.)]?\s+)?"
    r"(" + "|".join(re.escape(h) for h in _NAMED_HEADINGS) + r")(?:\s*[:])?\s*$",
    re.IGNORECASE,
)
_NUMBERED_HEADING_RE = re.compile(
    r"^(?:(?:#{1,4}\s+)|(?:(?:[IVXLCDM]{1,5}\.|[1-9]\d?(?:\.\d+)*\.?)\s+))"
    r"([A-Z][A-Za-z0-9 ,:/()'&-]{2,78})$"
)
_CAPTION_LINE_RE = re.compile(
    r"^\s*(?:FIG\.?|Fig\.?|FIGURE|Figure|TABLE|Table|EXTENDED\s+DATA)\s*[S]?\d",
)
_EXCLUDED_TAIL_RE = re.compile(
    r"^(?:references|bibliography|acknowledg(?:e)?ments)\b",
    re.IGNORECASE,
)

# Sentences expressing comparison, literature citation, or agreement are
# excluded from affirmative production attribution.
_COMPARISON_OR_CITATION_RE = re.compile(
    r"\b(?:compar(?:ed|ing|ison)\s+(?:with|to|against)|benchmark(?:ed|ing)?\s+(?:with|against)|"
    r"agreement\s+with|consistent\s+with|literature|previous(?:ly)?\s+(?:reported|work|stud(?:y|ies))|"
    r"prior\s+work|reported\s+(?:by|in)|et\s+al\.|Ref(?:s)?\.)\b",
    re.IGNORECASE,
)
_PRODUCTION_VERB_RE = re.compile(
    r"\b(?:computed|calculated|simulated|performed|obtained|evaluated|predicted|modeled|modelled|"
    r"run|running|executed|generated|solved|implemented|using|with|via|by|in)\b",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])")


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
    code_patterns: tuple[tuple[str, re.Pattern[str]], ...]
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
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for key in sorted(public_codes):
        credit = CODE_CREDITS.get(key) or {}
        display = str(credit.get("name") or key)
        code_names[key] = display
        reg_entry = reg_codes.get(key) or {}
        aliases = [str(a) for a in (reg_entry.get("aliases") or []) if isinstance(a, str) and a.strip()]
        tokens = sorted({key, display, *aliases}, key=len, reverse=True)
        # Skip ultra-short ambiguous lowercase tokens like "md" if any ever enter registry.
        usable = [t for t in tokens if len(t) >= 3]
        if not usable:
            continue
        alts = "|".join(re.escape(t) for t in usable)
        rx = re.compile(rf"(?<![A-Za-z0-9_-])(?:{alts})(?![A-Za-z0-9_-])", re.IGNORECASE)
        patterns.append((key, rx))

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
    if not s or len(s) > 90 or "=" in s:
        return None
    if _CAPTION_LINE_RE.match(s):
        return None
    if _NAMED_HEADING_RE.match(s):
        cleaned = re.sub(r"^#{1,4}\s+", "", s).rstrip(":").strip()
        return cleaned
    if s.endswith("."):
        return None
    m = _NUMBERED_HEADING_RE.match(s)
    if m:
        title = m.group(1).strip()
        # Reject lines that look like numeric data rows or equations.
        if sum(ch.isdigit() for ch in title) > len(title) // 3:
            return None
        return re.sub(r"^#{1,4}\s+", "", s).strip()
    return None


def split_sections(pages: Sequence[str]) -> list[SectionSpan]:
    """Split extracted 1-indexed pages into natural sections using academic or
    numbered headings, with a deterministic page-grouped fallback."""
    if not pages:
        return []

    spans: list[dict] = []
    cur: dict | None = None
    saw_heading = False

    for page_no, page_text in enumerate(pages, start=1):
        lines = (page_text or "").splitlines()
        for raw_line in lines:
            heading = _match_heading(raw_line)
            if heading is not None:
                saw_heading = True
                if cur is not None:
                    spans.append(cur)
                cur = {"title": heading, "page_lines": {page_no: [raw_line]}}
            else:
                if cur is None:
                    cur = {"title": "Preamble", "page_lines": {}}
                cur["page_lines"].setdefault(page_no, []).append(raw_line)
        if cur is not None and page_no not in cur["page_lines"]:
            # Blank page inside an active section still belongs to that section.
            cur["page_lines"][page_no] = []

    if cur is not None:
        spans.append(cur)

    if not saw_heading:
        # Deterministic fallback when no natural headings are detected.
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
        if _EXCLUDED_TAIL_RE.match(raw["title"]):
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
    """Extract only the opening sentence of a figure caption (bounded <= 240 chars)
    so trailing prose from a subsequent section on the same page cannot leak in."""
    first_para = caption_text.split("\n\n", 1)[0].strip()
    flat = re.sub(r"\s+", " ", first_para)
    parts = _SENTENCE_SPLIT_RE.split(flat, maxsplit=1)
    head = parts[0] if parts else flat
    return head[:240].strip()


def _assign_captions(sections: Sequence[SectionSpan], captions: Sequence[Caption]) -> dict[int, list[Caption]]:
    """Assign each detected figure caption to its owning section on pdf_page."""
    by_sec: dict[int, list[Caption]] = {s.index: [] for s in sections}
    for cap in captions:
        candidates = [s for s in sections if cap.pdf_page in s.page_texts]
        if not candidates:
            continue
        chosen = candidates[0]
        if len(candidates) > 1:
            needle = normalize_quote(_caption_opening_sentence(cap.text)[:80])
            if needle:
                for sec in candidates:
                    if needle in normalize_quote(sec.page_texts[cap.pdf_page]):
                        chosen = sec
                        break
        by_sec[chosen.index].append(cap)
    return by_sec


def _assign_claim_sections(sections: Sequence[SectionSpan], claim: dict) -> list[int]:
    """Match a finalized eligible claim to owning section index(es) using both
    page numbers and normalized quote matching (distinguishing sections sharing
    a page, and preserving merged_pages/merged_quotes from duplicate collapse)."""
    pages: list[int] = []
    for p in list(claim.get("pages") or []) + list(claim.get("merged_pages") or []):
        if isinstance(p, int) and p not in pages:
            pages.append(p)
    quotes: list[str] = []
    primary_quote = claim.get("quote")
    if isinstance(primary_quote, str) and primary_quote.strip():
        quotes.append(primary_quote.strip())
    for q in claim.get("merged_quotes") or []:
        if isinstance(q, str) and q.strip() and q.strip() not in quotes:
            quotes.append(q.strip())

    matched: list[int] = []
    norm_quotes = [normalize_quote(q) for q in quotes if normalize_quote(q)]
    for page_no in pages:
        cands = [s for s in sections if page_no in s.page_texts]
        if not cands:
            continue
        if len(cands) == 1:
            if cands[0].index not in matched:
                matched.append(cands[0].index)
            continue
        # Multiple sections share this page: require normalized quote match in
        # the section's slice of that page (never guessing arbitrarily).
        hit_any = False
        for sec in cands:
            norm_slice = normalize_quote(sec.page_texts[page_no])
            if any(nq in norm_slice for nq in norm_quotes):
                if sec.index not in matched:
                    matched.append(sec.index)
                hit_any = True
        if not hit_any:
            # Fallback: try matching against full section text for quotes that wrap a page break.
            for sec in cands:
                norm_full = normalize_quote(sec.text)
                if any(nq in norm_full for nq in norm_quotes):
                    if sec.index not in matched:
                        matched.append(sec.index)
                    hit_any = True
    if not matched and norm_quotes:
        # Claim without page numbers (e.g. offline text fixture): match quote across sections.
        for sec in sections:
            norm_full = normalize_quote(sec.text)
            if any(nq in norm_full for nq in norm_quotes):
                matched.append(sec.index)
    return matched


def build_section_subgraph(
    target_nodes: Sequence[str],
    *,
    max_nodes: int = MAX_SUBGRAPH_NODES,
) -> dict:
    """Build a bounded 1-hop OMAI subgraph for a section's eligible target nodes.

    Includes eligible target nodes present in the packaged graph plus their
    immediate direct upstream inputs (1-hop predecessors) up to ``max_nodes``,
    emitting only actual graph edges from ``build_graph_dict(DOMAINS)``.
    """
    pmap = _packaged_map()
    targets = sorted({n for n in target_nodes if n in pmap.nodes_by_id})
    selected: list[str] = list(targets[:max_nodes])
    selected_set = set(selected)
    target_set = set(targets)

    # Collect immediate 1-hop inputs deterministically.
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
    sec_claims: Sequence[dict],
    sec_captions: Sequence[Caption],
) -> list[str]:
    """Collect bounded section-local sentences anchored to verified claim quotes
    and figure caption opening sentences (never bare mentions across unrelated
    paragraphs or page-tail text past a caption)."""
    flat = re.sub(r"\s+", " ", section.text).strip()
    sentences = _SENTENCE_SPLIT_RE.split(flat) if flat else []
    norm_sentences = [normalize_quote(s) for s in sentences]

    chosen_idx: set[int] = set()
    for claim in sec_claims:
        quotes = [claim.get("quote") or ""] + list(claim.get("merged_quotes") or [])
        for q in quotes:
            nq = normalize_quote(q)
            if not nq:
                continue
            for idx, ns in enumerate(norm_sentences):
                if nq in ns:
                    chosen_idx.add(idx)
                    if idx > 0:
                        chosen_idx.add(idx - 1)
                    if idx + 1 < len(sentences):
                        chosen_idx.add(idx + 1)

    evidence = [sentences[i] for i in sorted(chosen_idx)]
    for cap in sec_captions:
        opening = _caption_opening_sentence(cap.text)
        if opening:
            evidence.append(opening)
    return evidence


def _attribute_recommended_code(
    section: SectionSpan,
    sec_claims: Sequence[dict],
    sec_captions: Sequence[Caption],
    compatible_ids: frozenset[str],
) -> tuple[str | None, str]:
    """Attribute recommended_code ONLY when affirmative section-local production
    evidence unambiguously identifies a single compatible public code."""
    if not compatible_ids:
        return None, "unattributed"
    pmap = _packaged_map()
    evidence = _evidence_sentences(section, sec_claims, sec_captions)
    attributed: set[str] = set()
    for sent in evidence:
        if _COMPARISON_OR_CITATION_RE.search(sent):
            continue
        if not _PRODUCTION_VERB_RE.search(sent):
            continue
        for code_id, rx in pmap.code_patterns:
            if code_id in compatible_ids and rx.search(sent):
                attributed.add(code_id)
    if len(attributed) == 1:
        return next(iter(attributed)), "attributed"
    if len(attributed) > 1:
        return None, "ambiguous"
    return None, "unattributed"


def build_sections_offline(
    pages: Sequence[str],
    claims: Sequence[dict],
    *,
    max_subgraph_nodes: int = MAX_SUBGRAPH_NODES,
) -> list[dict]:
    """Pure offline entry point: split ``pages`` into natural sections, attach
    captions and finalized eligible value claims, build a bounded 1-hop OMAI
    subgraph per section, and resolve compatible + recommended public codes."""
    sections = split_sections(pages)
    if not sections:
        return []
    captions_by_sec = _assign_captions(sections, find_captions(pages))
    claims_by_sec: dict[int, list[dict]] = {s.index: [] for s in sections}
    for claim in claims:
        if not is_eligible_value_claim(claim):
            continue
        for sec_idx in _assign_claim_sections(sections, claim):
            claims_by_sec[sec_idx].append(claim)

    out: list[dict] = []
    for sec in sections:
        sec_claims = claims_by_sec[sec.index]
        sec_captions = captions_by_sec[sec.index]
        target_nodes = sorted({
            str(c["node_id"]).strip()
            for c in sec_claims
            if isinstance(c.get("node_id"), str) and c["node_id"].strip()
        })
        subgraph = build_section_subgraph(target_nodes, max_nodes=max_subgraph_nodes)
        compatible = _compatible_public_codes(target_nodes)
        compat_ids = frozenset(c["id"] for c in compatible)
        rec_code, status = _attribute_recommended_code(sec, sec_claims, sec_captions, compat_ids)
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
