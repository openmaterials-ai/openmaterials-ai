<p align="center"><img src="docs/assets/logo.svg" width="72" alt="the OpenMaterials mark"></p>

# openmaterials-ai

[![OpenMaterials map version](https://openmaterials.ai/badge/db978b501ace.svg)](https://openmaterials.ai/) [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25167524.svg)](https://doi.org/10.5281/zenodo.25167524)

OpenMaterials is an open, versioned map of materials physics. It links **165 quantities** through **160 operators**, maps **51 codes** onto the shared nodes, and attaches **90 sourced values** with provenance and content hashes. Data is plain JSON under **CC BY 4.0**, and the `omai` Python kernel is **Apache 2.0**.

```bash
pip install openmaterials-ai          # Python 3.11+
```

Explore online: [Interactive map](https://openmaterials.ai/map/) · [51 codes bibliography](https://openmaterials.ai/codes/) · [Cross-code agreement](https://openmaterials.ai/agreement/) · [Playground](https://openmaterials.ai/play/) · [Lean 4 proofs](https://openmaterials.ai/lean/) · [Full specification](https://openmaterials.ai/document/) ([PDF](docs/openmaterials.pdf))

## What is on the map (`db978b501ace`)

| Artifact | Count | Where it lives |
|---|---|---|
| Typed quantities | **165** (151 observable, 11 hidden, 3 parameter) | `docs/data/graph.json`, `catalog.json` |
| Directed links | **361** (319 formula, 42 parameter) | `docs/data/graph.json` |
| Symbolic operators | **160** across **19** tiers | `omai/*/operator/`, `map/log.jsonl` |
| Code representations | **51** codes and workflows | `docs/data/codes.json`, `index/codes/` |
| Committed values | **90** (84 simulations, 6 measurements) | `docs/data/instances/` |
| Lean 4 formalization | **160** node dimensions, **85** proven operator theorems (Lean 4.35.0) | `lean/bridge/`, `docs/data/formula_bindings.json` |
| Bound plots | **24** standard literature plots | `omai/data/plot_bindings.json` |

## Quickstart

### Command line (`omai`)

```bash
omai info                                      # version and live map counts
omai resolve "quasi-harmonic approximation"    # resolve a phrase to node/operator UIDs
omai plots PhononDOS                           # list standard plots bound to a quantity
omai validate path/to/record.json              # validate a SimulationRecord against schema
```

### Python

```python
import omai
from omai.plot_bindings import plot_bindings_for
from omai.formula_bindings import formula_bindings_for

print(omai.__version__)
print([p["id"] for p in plot_bindings_for("PhononDOS", kind="node")])
print([b["id"] for b in formula_bindings_for("PowerFactor", kind="node")])
```

Run the self-contained tour from a clone (needs no external simulation codes):

```bash
python examples/quickstart.py
```

It builds the operator DAG, derives molar heat capacity from a phonon frequency array, and cross-checks two inputs at a gauge-invariant observable.

### Optional extras

```bash
pip install "openmaterials-ai[parser]"         # PDF paper parser (requires ANTHROPIC_API_KEY)
pip install "openmaterials-ai[distance]"       # omdc structure/phonon distance metrics
pip install "openmaterials-ai[distance,mace]"  # MACE-MP-0 traversal encoder
pip install "openmaterials-ai[distance,amd]"   # Average Minimum Distance geometry channel
pip install -e ".[dev]"                        # contributor setup (pytest, ruff, mypy, parser)
```

## Sub-map export (Mermaid)

Any sub-map exports as a Mermaid flowchart (`python -m omai.mermaid <node>`), and the playground's **Sub-map** tab has a **Copy as Mermaid** button for any view you build:

```mermaid
flowchart LR
  ForceConstants_order_2["ForceConstants[order=2]"]:::observable
  BareDynamicalMatrix["BareDynamicalMatrix"]:::observable
  DynamicalMatrix["DynamicalMatrix"]:::observable
  Frequency["Frequency"]:::observable
  PhononDOS["PhononDOS"]:::observable
  ForceConstants_order_2 -- "compute dynamical matrix" --> BareDynamicalMatrix
  BareDynamicalMatrix -- "identity dm" --> DynamicalMatrix
  DynamicalMatrix -- "compute dispersion" --> Frequency
  Frequency -- "compute dos" --> PhononDOS
  classDef observable fill:#eef2ff,stroke:#4f46e5,color:#312e81;
  classDef hidden fill:#f4f6fa,stroke:#7c89a0,color:#3d4149;
  classDef parameter fill:#f6f7f9,stroke:#94a3b8,color:#475569;
```

## Contributing a value or rebuilding locally

To contribute a value, add a JSON record under `docs/data/instances/` and open a pull request. Contributors keep ownership of their work (no CLA, no copyright assignment: see [CONTRIBUTING.md](CONTRIBUTING.md) and [GOVERNANCE.md](GOVERNANCE.md)).

From a source checkout:

```bash
pytest                                         # run the test suite (tests/distance skips without extras)
CUDA_VISIBLE_DEVICES="" python -m omai.map_data  # rebuild docs/data/*.json, badges, value pages, sitemap
omai build index                               # rebuild index/codes/*.json
omai validate                                  # verify plot bindings, formula bindings, and briefs
```

To rebuild `docs/document/index.html` from `docs/openmaterials.tex`, install **pandoc 2.9.2.1** (exact version pinned in `omai/doc_html.py`) and run `PYTHONPATH=. python -m omai.doc_html`.

## Repository layout

```
map/                 # append-only log-first protocol store (log.jsonl, current/, GENESIS)
index/               # source registry: per-code coverage (index/codes/) and 11 paper records (index/papers/)
omai/
  cli.py             # unified `omai` CLI dispatcher
  operator/          # Spaces, Operators, sympy formulas, gauge discipline, dimensions, identity
  representation/    # units, normalizations, per-code specs, execute/compose/cross-check runtime
  <15 domain pkgs>/  # thermal_transport, dft_ground_state, mechanics, stability, thermochemistry,
                     #   quasiharmonic, molecular, electronic_transport, materials,
                     #   thermodynamic_identities, composites, analog_device_metrology, cure_kinetics,
                     #   device_thermal, thermoset_continuum
  paper_parser/      # PDF -> gated evidence proposal (six stages) + figure-caption verifier
  map_data.py        # unified multi-domain export -> docs/data/*.json, docs/i/, docs/sitemap.xml
  store.py           # log-first store: push, read, diff, verify
omdc/                # graded distances between atomic configurations and phonon populations
omds/                # simulation-distance layer over lineage records
lean/bridge/         # Lean 4.35.0 + Physlib dimension declarations and compiled formula proofs
infra/
  site/              # Cloudflare Worker for /l/*, /s/*, /m/*, /badge/*, /oembed
  learn-proxy/       # cost-gated Cloudflare Worker relaying the playground's Learn tab
examples/            # runnable tours (quickstart.py, distance_quickstart.py)
experiments/         # cross-code material studies (silicon_tersoff, germanium, NaCl)
docs/                # openmaterials.ai static site, openmaterials.tex/pdf, and docs/specs/
tests/               # pytest suite
```

## Technical specifications & maintainer guide

Detailed contracts and reference material live in `docs/specs/`:

- [Lineages, derived records, and shareable links](docs/specs/lineage-and-sharing.md): derived reductions, `#x=` fragments, `/l/`, `/s/`, `/i/` permalinks, envelopes, and datasheet viewer rules.
- [The Lean 4 layer](docs/specs/lean-layer.md): `lean/bridge/`, Physlib crosswalk, compiled bridges, local Mathlib proofs, and scope limits.
- [Plot bindings specification](docs/specs/plot-bindings.md): field, sweep, mode, band, and parity plots, `sweep_curves` joining rules, and `mlip.force-parity`.
- [Library contract, golden vectors, and versioning](docs/specs/library-contract.md): public Python API table, schema gate, dataset/model citations, wheel vectors, and semantic versioning.
- [Models, releases, and private overlays](docs/specs/models-releases-overlays.md): record formats for models, code releases, and private overlays.
- [External-solve snapshots](docs/external-solve-snapshots.md): stable detached snapshot API for graph-frontier consumers.
- [Contributing](CONTRIBUTING.md) · [Product overview](PRODUCT.md) · [Governance](GOVERNANCE.md) · [Changelog](CHANGELOG.md)

## Structure and stewardship

OpenMaterials is maintained by Da Vinci Labs. The map data (`map/`, `docs/data/`, `index/`) is licensed under [CC BY 4.0](LICENSE-DATA), and the Python kernel (`omai/`, `omdc/`, `omds/`) is licensed under [Apache 2.0](LICENSE). The web interfaces and AI extraction tooling are built by Da Vinci Labs on top of the commons ([GOVERNANCE.md](GOVERNANCE.md)). Cite via [CITATION.cff](CITATION.cff), naming the map version (`docs/data/version.json`) and, through provenance, the original sources.
