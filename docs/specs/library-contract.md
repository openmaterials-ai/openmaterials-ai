# Library contract, golden vectors, and versioning

From 0.1.0, `openmaterials-ai` is the single implementation of record identity, shape validation, and rendering. Downstream pipelines (such as mapengine and MaterialsCodeGraph) import it directly in Python, and non-Python implementations (such as the TypeScript Worker) assert parity against the golden vectors shipped inside the wheel.

See also: [models-releases-overlays.md](models-releases-overlays.md) and [../external-solve-snapshots.md](../external-solve-snapshots.md).

## Public functions

| Function | Contract |
|---|---|
| `omai.lineages.lineage_id(lineage)` | The record id: sha256 of the canonical lineage. Identity is the lineage alone. |
| `omai.lineages.canonical_id(lineage, execution=None, artifacts=None)` | The same id. Execution and artifacts are accepted for older call sites and ignored. |
| `omai.lineages.record_lineage(record)` | A record's lineage, accepting the legacy `recipe` key. |
| `omai.lineages.record_simulation(...)` | Writes a strict, checksummed record. |
| `omai.schema.simulation_record_schema()` | The SimulationRecord as JSON Schema draft 2020-12, closed objects. |
| `omai.schema.validate_record(record)` | Every schema violation as a readable message; an empty list means valid. |
| `omai.render.render_kappa / render_molar_cp / render_reaction_energy / render_composite_kappa / render_interface_conductance / render_cure_conversion / render_glass_transition` | A typed result to a map evidence `Instance`. |
| `omai.render.provenance(run_ref=None, what, map_version=...)` | The `Source` every rendered instance carries, stamping the graph version (`graph_version` in `version.json`) passed as `map_version`. |
| `omai.evidence.resolve(kind, uid, roots=None)` | Where a registered configuration, dataset, or model uid lives, or `None` when no root registers it. |
| `omai.evidence.model_uid(digests)` | A model's uid: the sha256 of its one evaluated file, or of the sorted manifest of several. |
| `omai.evidence.model_citations(lineage, roots=None)` | Every model a lineage cites, resolved; a report that refuses nothing. |
| `omai.evidence.code_releases(roots=None)` | `{representation: {aliases, releases}}` for every representation. |
| `omai.evidence.private_reasons(record, registry=None)` | Why a record cites evidence that is not public, `[{field, kind}]`; `[]` when it cites none. |
| `omai.lineages.unregistered_for(lineage, roots=None)` | The `unregistered` list a producer declares: each cited configuration, dataset, or model uid no root registers, as `{kind, uid}`. |
| `omai.lineages.release_check(execution, codes=None, roots=None)` | The `execution.registry` rows that resolve to no registered release, each with its reason; a report that refuses nothing. |
| `omai.overlays.load(roots)` | The private overlays among `roots`, checked against the public root and each other; a refused one raises `OverlayError`. |
| `omai.overlays.overlay_version(root)` | An overlay's version: the sha256 of its base and every file except `overlay.json`. |

## Schema gate and legacy normalization

The schema is a **shape gate**. Checking that `id == lineage_id(lineage)`, that the node resolves against the live map, and running the contribution gates in `omai.gates` are separate checks.

The schema describes current records carrying their lineage under `lineage`. Legacy records using the pre-rename `recipe` key are refused by `validate_record`, though `record_lineage` continues to read them forever. Normalize legacy records before validating (`{**record, "lineage": record_lineage(record)}` without `"recipe"`).

## Model, dataset, and configuration citations

A lineage cites a model by its bare uid (64 lowercase hex characters) under fixed keys so one model compares across codes:

- `conditions.potential_sha256` — the model evaluated;
- `conditions.base_potential_sha256` — the base model a training run starts from;
- `conditions.calibration_sha256` — the calibration a `SetVoltage` device model reads (fixed by ruling; never registered publicly).

A lineage cites a dataset (a labelled structure set registered under `docs/data/datasets/` once registered) by its bare uid under `omai.evidence.DATASET_KEYS` (published in the registry as `dataset_keys`):

- `conditions.heldout_set_sha256` on `PotentialForceFitError`;
- `conditions.structure_set_sha256` on `Forces`.

A dataset's uid is the sha256 of its single file. Its record states frame and atom counts, elements, licence, provenance with the reference method, and a label block `{reader, energy, forces, virial?, stress?}` governed by `omai.evidence.LABEL_RULES` (for GPUMD v4.7: ASCII case-insensitive `energy`, `force`/`forces`, `virial`, `stress`). Dataset records carry no `aliases`. CI never reads raw dataset files; registrants run `python -m omai.tools.register_dataset` once and commit the record it writes. A model record may name its training dataset as `training_set_sha256`.

Model, dataset, and configuration uids resolve against `roots`: `docs/data/` in a source tree and `omai/data/registry.json` in an installed wheel (written by `omai.map_data` and published at `docs/data/registry.json`). `validate_light`, `record_light`, and `record_simulation` refuse an unresolved uid unless listed in top-level `unregistered: [{kind, uid}]`. `unregistered`, `lineage_version`, and `overlay_version` sit outside identity. A record with non-empty `unregistered`, non-null `overlay_version`, an unregistered citation/dataset uid, or an `execution.registry` row naming an unknown or `"visibility": "private"` code cites private evidence (`private_reasons`, mirrored byte-for-byte in `omai/data/private-members.js` / `docs/assets/private-members.js`).

## Code release resolution

`execution.registry` rows have shape `{id, name, spdx, license_source, source, version}` (nullable `version`). A row resolves when `id` matches a representation or one of its aliases (`quantum-espresso` for `qe`) and `version` matches a registered `version` or `tag` verbatim; a null version resolves only for a code with no registered release when execution carries `image_digest` or `container_digest`. `validate_light` reports unresolved rows under `unresolved_registry_rows` without refusing writes.

## Golden vectors

`omai/vectors/*.json` ship inside the wheel:

- `lineage_ids.json`: 32 lineages with canonical JSON, `lineage_id`, and `canonical_id` (commons conformance targets, 27 adversarial float/int vectors, and the kaldo external-solve fixture).
- `records.json`: 35 full records with their ids, including artifacts/mirrors, `unregistered`/`lineage_version`/`overlay_version`, and production Cut 1 proof bytes.
- `render.json`: 15 renderer inputs and rendered instances (11 platform-served without `run_ref`, 4 committed with `run_ref`).
- `configurations.json`: committed Si configuration structure, canonical JSON, and uid `7b5e77b1...` (plus alias `55bf22ca...`; computing canonical JSON requires `spglib`).
- `models.json`: model uid fixtures (single file, two-file manifest, and `training_state` companion).
- `releases.json`: release-check cases against registered releases.
- `private.json`: private-evidence cases checked identically in Python and `private-members.js`.

A vector whose id changes is a canonicalization defect, never a reason to regenerate; `python -m omai.tools.gen_vectors` refuses to write on a pin mismatch.

## Rendering, number types, and versioning

- **Rendering:** omitted `uncertainty` when spread is absent or zero (single-seed runs); no `+/-` term when omitted; kappa detail prints 4 significant figures rounded half up while `value` and `uncertainty` keep full precision; `kappa=None` raises `TypeError`.
- **Number types:** a lineage hashes numbers as written (`1200` and `1200.0` mint different lineages). Each producer emits fixed JSON types.
- **Versioning:** semantic versioning with identity as the strongest promise. Before 1.0, changing `lineage_id`, canonical JSON, a vector id, or removing a public name takes a minor version; re-keyed nodes/configurations/models keep aliases while re-keyed edges record a `supersede` entry in `map/log.jsonl` and `CHANGELOG.md`. Adding a schema field, renderer, vector, public name, or representation takes a minor version; widening a schema field to accept existing valid producer shapes takes a patch. Consumers pin an exact version.

## Paper parser and figure-caption verification

```bash
python -m omai.paper_parser <pdf>                # writes a gated proposal; nothing lands
python -m omai.paper_parser <pdf> --apply --yes  # human-confirmed: writes instances
```

Requires `pip install "openmaterials-ai[parser]"` (included in `[dev]`) and `ANTHROPIC_API_KEY` (environment or repo-root `.env`; never printed or logged). The CLI also outputs an `envelope_fragment` for `play/#/play?tab=lineage&x=...` whose member ids equal the applied instance ids.

To verify a figure caption without an API key:

```bash
python -m omai.paper_parser.figures <pdf> --figure 3 --quote "..."
```

Checks that a caption matching `FIG. 3.`, `Fig. 3 |`, `Figure 3:`, or `FIG. S3.` opens with the 5–25 word quote (exits 0 verified, 1 not found, 2 malformed/unreadable). Always review printed openings manually because wrapped body text ending in `Fig. 3.` can match.
