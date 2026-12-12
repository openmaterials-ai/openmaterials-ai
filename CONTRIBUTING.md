# Contributing to OpenMaterials

Thank you for your interest in contributing. This guide summarizes development setup, testing, data regenerators, and licensing. For the full governance model and amendment gates, see [GOVERNANCE.md](GOVERNANCE.md).

## Development setup

Requires Python 3.11 or later:

```bash
git clone https://github.com/openmaterials-ai/openmaterials-ai.git
cd openmaterials-ai
pip install -e ".[dev]"
```

Optional extras:

- `pip install -e ".[dev,distance,amd]"` — enables the `omdc` distance test suite (`tests/distance/`).
- `pip install -e ".[dev,distance,mace]"` — adds the MACE-MP-0 encoder.
- `pip install -e ".[parser]"` — paper parser dependencies (already included in `[dev]`).

## Running tests

```bash
pytest                               # full test suite (tests/distance skips cleanly without distance extras)
pytest tests/distance -q             # distance layer tests (requires .[distance])
ruff check omai tests                # style and lint checks
```

## Regenerators

Generated files under `docs/data/`, `index/`, and `docs/codes/` are checked by tests and must be committed alongside source changes:

```bash
CUDA_VISIBLE_DEVICES="" python -m omai.map_data  # docs/data/*.json, badges, docs/i/, docs/sitemap.xml
python -m omai.index_data                        # index/codes/*.json and index/README.md
python -m omai.formula_bindings                  # omai/data & docs/data/formula_bindings.json
python -m omai.map_layers                        # docs/data/map_layers.json and docs/badge/stat/lean.svg
python -m omai.plot_bindings                     # omai/data & docs/data/plot_bindings.json
python -m omai.code_pages                        # docs/codes/<key>/ landing pages
```

You can also run checks and generators via the unified `omai` CLI (`omai validate`, `omai build --help`).

To rebuild `docs/document/index.html` from `docs/openmaterials.tex`, install **pandoc 2.9.2.1** (exact version pinned in `omai/doc_html.py`) and run `PYTHONPATH=. python -m omai.doc_html`.

To rebuild and verify the Lean 4 bridge (`lean/bridge/`), run `./lean/bridge/check.sh` (or `cd lean/bridge && lake exe cache get && lake build --wfail`).

## Licensing of contributions

This project uses two licenses:

- **Code** (for example, the `omai/`, `omdc/`, and `omds/` packages) is licensed under the **Apache License, Version 2.0**. See [LICENSE](LICENSE).
- **Map data** (for example, `map/`, `docs/data/`, and `index/`) is licensed under **CC BY 4.0**. See [LICENSE-DATA](LICENSE-DATA).

When you contribute code, you contribute it under Apache-2.0. When you contribute to the map or other data, you contribute it under CC BY 4.0.

## No CLA, no copyright assignment

This project does **not** require a Contributor License Agreement and does **not** ask you to assign copyright. Contributors retain ownership of their contributions; they are simply licensed to the project (and to everyone) under the applicable license above.

## Attribution

Credit is part of the infrastructure of this project. When you add or map an external code, dataset, or result, include the citation, DOI, license, and source URL as the existing entries in `docs/data/codes.json` do. Do not remove or alter existing attribution, copyright, or license notices. Register a code release by appending it to `docs/data/releases/<representation>.json` with its tag, commit and date, and the license read at that tag, then run `python -m omai.map_data` and `python -m omai.index_data`. A registered release is never edited or removed.

## Change process

Changes to the map are recorded by appending to `map/log.jsonl` and pass through the review gates described in [GOVERNANCE.md](GOVERNANCE.md). Please read that document before proposing map changes.

The map page draws Lean status from `docs/data/map_layers.json`, which `python -m omai.map_layers` writes, together with `docs/badge/stat/lean.svg`, from `docs/data/formula_bindings.json`, `docs/data/graph.json`, the bridge sources `lean/bridge/*.lean`, `lean/bridge/build-evidence.json`, the paper records `index/papers/*.json` and `omai/data/projects.json`. Run it after `python -m omai.formula_bindings` and `python -m omai.map_data` whenever the catalog, a binding, a bridge file or a paper record changes, including an edit that only moves lines in a bridge file, since the map links each bridge declaration to its line. `tests/test_map_layers.py` fails while the committed file is stale.

## Code of Conduct

Participation in this project is governed by our [Code of Conduct](CODE_OF_CONDUCT.md).
