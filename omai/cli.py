"""Unified lightweight CLI dispatcher for openmaterials-ai (`omai`).

Subcommands:
    omai info       Show package version and live map counts
    omai resolve    Resolve a physics label or method phrase to node/operator UIDs
    omai plots      List standard bound plots (all, or for one node/operator)
    omai validate   Validate SimulationRecord JSON files or repo generated checks
    omai build      Dispatch to repository data/site regenerators (checkout only)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import omai

_REPO_ROOT = Path(__file__).resolve().parents[1]

_BUILD_TARGETS: dict[str, tuple[str, str]] = {
    "map": ("omai.map_data", "Rebuild docs/data/*.json, badges, value pages, and sitemap"),
    "index": ("omai.index_data", "Rebuild index/codes/*.json and index/README.md"),
    "bindings": ("omai.formula_bindings", "Rebuild formula_bindings.json in omai/data and docs/data"),
    "layers": ("omai.map_layers", "Rebuild docs/data/map_layers.json and docs/badge/stat/lean.svg"),
    "plots": ("omai.plot_bindings", "Rebuild plot_bindings.json in omai/data and docs/data"),
    "codes": ("omai.code_pages", "Rebuild docs/codes/<key>/ landing pages"),
    "doc": ("omai.doc_html", "Rebuild docs/document/index.html from docs/openmaterials.tex (needs pandoc 2.9.2.1)"),
}

_BUILD_ALL_ORDER = ("map", "index", "bindings", "layers", "plots", "codes")


def _checkout_root() -> Path | None:
    """Return the repo root if running from a source checkout with docs/data/."""
    if (_REPO_ROOT / "docs" / "data" / "graph.json").is_file() and (_REPO_ROOT / "map" / "log.jsonl").is_file():
        return _REPO_ROOT
    return None


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _collect_info() -> dict[str, Any]:
    from omai.formula_bindings import _packaged_bindings as packaged_formula_bindings
    from omai.plot_bindings import _packaged_bindings as packaged_plot_bindings

    root = _checkout_root()
    fb = packaged_formula_bindings()
    pb = packaged_plot_bindings()
    cov = fb["coverage"]

    info: dict[str, Any] = {
        "package": "openmaterials-ai",
        "version": omai.__version__,
        "plots": len(pb["plots"]),
        "lean_operators_proved": cov.get("operators_proved", cov.get("operators_compiled", 0)),
        "lean_operators_physlib": cov.get("operators_compiled", 0),
        "lean_operators_local": cov.get("operators_compiled_local", 0),
    }

    if root is not None:
        data = root / "docs" / "data"
        graph = _load_json(data / "graph.json")
        codes = _load_json(data / "codes.json")
        instances = _load_json(data / "instances.json")
        version = _load_json(data / "version.json")
        lean = _load_json(data / "lean.json")
        roadmap = _load_json(data / "lean_roadmap.json")
        nodes = graph["nodes"]
        links = graph["links"]
        param_links = sum(1 for link in links if link.get("kind") == "param")
        kinds = [inst["source"]["kind"] for inst in instances]
        info.update({
            "source": "checkout",
            "map_version": version["version"][:12],
            "quantities": len(nodes),
            "observable": sum(1 for n in nodes if n["type"] == "observable"),
            "hidden": sum(1 for n in nodes if n["type"] == "hidden"),
            "parameter": sum(1 for n in nodes if n["type"] == "parameter"),
            "links": len(links),
            "formula_links": len(links) - param_links,
            "parameter_links": param_links,
            "operators": len(roadmap["rows"]),
            "tiers": len(graph["tiers"]),
            "codes": len(codes),
            "values": len(instances),
            "simulations": kinds.count("simulation"),
            "measurements": kinds.count("measurement"),
            "lean_node_dimensions": len(lean["nodes"]),
        })
    else:
        from omai.map_data import DOMAINS, build_codes, build_graph_dict

        graph = build_graph_dict(DOMAINS)
        codes = build_codes(DOMAINS)
        nodes = graph["nodes"]
        links = graph["links"]
        param_links = sum(1 for link in links if link.get("kind") == "param")
        info.update({
            "source": "package",
            "quantities": len(nodes),
            "observable": sum(1 for n in nodes if n["type"] == "observable"),
            "hidden": sum(1 for n in nodes if n["type"] == "hidden"),
            "parameter": sum(1 for n in nodes if n["type"] == "parameter"),
            "links": len(links),
            "formula_links": len(links) - param_links,
            "parameter_links": param_links,
            "operators": cov.get("operators_total", len({link["op"] for link in links if link.get("op")})),
            "tiers": len(graph["tiers"]),
            "codes": len(codes),
        })
    return info


def _cmd_info(args: argparse.Namespace) -> int:
    info = _collect_info()
    if args.json:
        print(json.dumps(info, indent=2))
        return 0
    header = f"openmaterials-ai {info['version']}"
    if "map_version" in info:
        header += f" (map {info['map_version']})"
    print(header)
    print(
        f"Quantities:  {info['quantities']} "
        f"({info['observable']} observable, {info['hidden']} hidden, {info['parameter']} parameter)"
    )
    print(
        f"Links:       {info['links']} "
        f"({info['formula_links']} formula, {info['parameter_links']} parameter)"
    )
    print(f"Operators:   {info['operators']} across {info['tiers']} tiers")
    print(f"Codes:       {info['codes']}")
    if "values" in info:
        print(
            f"Values:      {info['values']} "
            f"({info['simulations']} simulations, {info['measurements']} measurements)"
        )
    if "lean_node_dimensions" in info:
        print(
            f"Lean 4:      {info['lean_node_dimensions']} node dimensions, "
            f"{info['lean_operators_proved']} proven operators "
            f"({info['lean_operators_physlib']} Physlib, {info['lean_operators_local']} local)"
        )
    else:
        print(
            f"Lean 4:      {info['lean_operators_proved']} proven operators "
            f"({info['lean_operators_physlib']} Physlib, {info['lean_operators_local']} local)"
        )
    print(f"Plots:       {info['plots']} bound plots")
    return 0


def _cmd_resolve(args: argparse.Namespace) -> int:
    from omai.semantics import build_semantics, resolve

    root = _checkout_root()
    if root is not None and (root / "docs" / "data" / "semantics.json").is_file():
        semantics = _load_json(root / "docs" / "data" / "semantics.json")
    else:
        from omai.map_data import DOMAINS, build_graph_dict

        semantics = build_semantics(build_graph_dict(DOMAINS))

    query = " ".join(args.query)
    hits = resolve(query, semantics, limit=args.limit)
    if args.json:
        print(json.dumps(hits, indent=2))
        return 0
    if not hits:
        print(f"No matches for {query!r}.")
        return 0
    for hit in hits:
        uid = (hit.get("uid") or "")[:12]
        extras = []
        if hit.get("physlib"):
            extras.append("physlib")
        if hit.get("formal_bindings"):
            n = len(hit["formal_bindings"])
            extras.append(f"{n} Lean binding{'s' if n != 1 else ''}")
        suffix = f"  [{', '.join(extras)}]" if extras else ""
        print(f"{hit['score']:.2f}  {hit['kind']:4s}  {hit['id']}  ({uid}, {hit['why']}){suffix}")
    return 0


def _cmd_plots(args: argparse.Namespace) -> int:
    from omai.plot_bindings import _packaged_bindings, plot_bindings_for

    if args.element:
        rows = plot_bindings_for(args.element, kind=args.kind)
    else:
        rows = list(_packaged_bindings()["plots"])

    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print(f"No bound plots for {args.element!r}.")
        return 0
    for plot in rows:
        x = plot["x"]["node"] if "node" in plot["x"] else plot["x"].get("index", "?")
        y = plot["y"]["node"]
        ops = ", ".join(op["id"] for op in plot.get("operators", []))
        print(f"{plot['id']:38s}  {plot['relation']:6s}  {x} -> {y}  [{ops}]")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    if args.files:
        from omai.schema import validate_record

        failed = 0
        for raw_path in args.files:
            path = Path(raw_path)
            try:
                record = _load_json(path)
            except (OSError, json.JSONDecodeError) as exc:
                print(f"FAIL {path}: {exc}", file=sys.stderr)
                failed += 1
                continue
            errors = validate_record(record)
            if errors:
                print(f"FAIL {path}:", file=sys.stderr)
                for err in errors:
                    print(f"  - {err}", file=sys.stderr)
                failed += 1
            else:
                print(f"OK   {path}")
        return 1 if failed else 0

    root = _checkout_root()
    selected = {
        "plots": args.check_plots,
        "bindings": args.check_bindings,
        "briefs": args.check_briefs,
    }
    if not any(selected.values()):
        selected = {"plots": True, "bindings": True, "briefs": root is not None}

    if root is None:
        from omai.formula_bindings import _packaged_bindings as load_fb
        from omai.plot_bindings import _packaged_bindings as load_pb

        if selected["plots"]:
            pb = load_pb()
            print(f"OK   plot_bindings ({len(pb['plots'])} plots)")
        if selected["bindings"]:
            fb = load_fb()
            print(f"OK   formula_bindings ({len(fb['bindings'])} bindings)")
        if selected["briefs"]:
            print("SKIP briefs (requires a source checkout with docs/data/briefs/)")
        return 0

    checks: list[tuple[str, list[str]]] = []
    if selected["plots"]:
        checks.append(("plot_bindings", [sys.executable, "-m", "omai.plot_bindings", "--check"]))
    if selected["bindings"]:
        checks.append(("formula_bindings", [sys.executable, "-m", "omai.formula_bindings", "--check"]))
    if selected["briefs"]:
        checks.append(("briefs", [sys.executable, "-m", "omai.briefs"]))

    failed = 0
    for name, cmd in checks:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"FAIL {name}:", file=sys.stderr)
            if proc.stdout.strip():
                print(proc.stdout.strip(), file=sys.stderr)
            if proc.stderr.strip():
                print(proc.stderr.strip(), file=sys.stderr)
            failed += 1
        else:
            summary = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "ok"
            print(f"OK   {name} ({summary})")
    return 1 if failed else 0


def _cmd_build(args: argparse.Namespace) -> int:
    root = _checkout_root()
    if root is None:
        print("omai build requires a source checkout of openmaterials-ai (docs/ and map/ not found).", file=sys.stderr)
        return 1
    targets = list(_BUILD_ALL_ORDER) if args.target == "all" else [args.target]
    extra = list(args.extra)
    if extra and extra[0] == "--":
        extra = extra[1:]
    for target in targets:
        module = _BUILD_TARGETS[target][0]
        cmd = [sys.executable, "-m", module, *extra]
        print(f"==> {' '.join(cmd)}")
        proc = subprocess.run(cmd, cwd=root)
        if proc.returncode != 0:
            return proc.returncode
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omai",
        description="OpenMaterials CLI: inspect the physics map, resolve labels, list plots, validate records, and run regenerators.",
    )
    parser.add_argument("--version", action="version", version=f"openmaterials-ai {omai.__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="Show package version and live map counts")
    p_info.add_argument("--json", action="store_true", help="Emit JSON output")
    p_info.set_defaults(func=_cmd_info)

    p_res = sub.add_parser("resolve", help="Resolve a physics phrase or method name to typed node/operator UIDs")
    p_res.add_argument("query", nargs="+", help="Method name or quantity phrase to resolve")
    p_res.add_argument("-n", "--limit", type=int, default=8, help="Maximum hits to display (default: 8)")
    p_res.add_argument("--json", action="store_true", help="Emit JSON output")
    p_res.set_defaults(func=_cmd_resolve)

    p_plots = sub.add_parser("plots", help="List standard plots bound to map quantities and operators")
    p_plots.add_argument("element", nargs="?", help="Optional node or operator id to filter by")
    p_plots.add_argument("--kind", choices=("node", "operator"), default=None, help="Restrict lookup to node or operator")
    p_plots.add_argument("--json", action="store_true", help="Emit JSON output")
    p_plots.set_defaults(func=_cmd_plots)

    p_val = sub.add_parser("validate", help="Validate SimulationRecord JSON files or check generated repo metadata")
    p_val.add_argument("files", nargs="*", help="SimulationRecord JSON files to validate against the schema")
    p_val.add_argument("--check-plots", action="store_true", help="Check plot bindings against the live map")
    p_val.add_argument("--check-bindings", action="store_true", help="Check Lean formula bindings against the live map")
    p_val.add_argument("--check-briefs", action="store_true", help="Check all code briefs under docs/data/briefs/")
    p_val.set_defaults(func=_cmd_validate)

    target_help = ", ".join(f"{k} ({v[0]})" for k, v in _BUILD_TARGETS.items())
    p_build = sub.add_parser(
        "build",
        help="Run repository regenerators (source checkout only)",
        description=f"Targets: all, {target_help}.",
    )
    p_build.add_argument("target", choices=(*_BUILD_TARGETS.keys(), "all"), help="Regenerator target to run")
    p_build.add_argument("extra", nargs=argparse.REMAINDER, help="Extra arguments forwarded to the target module")
    p_build.set_defaults(func=_cmd_build)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
