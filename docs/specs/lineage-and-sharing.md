# Lineages, derived records, and shareable links

This specification documents derived records, the lineage glossary, shareable `#x=` fragments and envelopes, canonical permalinks (`/l/`, `/s/`, `/i/`), the static datasheet viewer, distance displays, and cross-code agreement.

## Derived records

A value computed from other committed values is a derived record. It carries `derived_from = {operator, operator_uid, inputs}` beside `simulation`, outside the lineage, so it changes no id.

`omai/data/derived_reductions.json` lists the operators that may derive a value (`contract_power_factor`, `sum_thermal_conductivity`, and `contract_zt`), each with its output node, its ordered input nodes, and the component rows it admits.

The build refuses a derived record when:

- its `operator_uid` is not live;
- its inputs are not committed records on the listed nodes;
- its components form no row;
- its inputs and output are not at one temperature to `1e-6 K`; or
- its other conditions or materials disagree.

Configuration uids on inputs must agree: the output carries that uid even when only one input carries it, and none when no input carries one.

A run is named by a record's `simulation` backref, else by its `source.ref`. The power factor requires `sigma`, `S`, and the output at equal conditions apart from component and temperature, and `sigma` and `S` from one run. `contract_zt` follows `derived_from` from the power factor to `sigma` and `S` and from the total to `kappa_e`, refusing the ZT unless all three trace to one run. A power factor or total recorded without `derived_from` counts as its own run. A `source.ref` must be a non-empty string, and it names one run only as far as its writer made it specific (`paper:<key>` covers every run the paper reports, and a bare code name such as `amset` covers every run of that code). The `sigma`, `S`, and `kappa_e` of one run must backref one simulation record, or none of them: a run split over two simulation records, or a chain where only some records carry a backref, is refused. The build does not recompute a derived value from its inputs.

## Glossary

- **THE LINEAGE (the schema):** one versioned artifact holding the derivation graph and the instance-format rules, published as `docs/data/lineage.json` with an append-only version chain in `docs/data/versions.json`. Its rolling `lineage_version` is a content hash over both halves; the six gates are its amendment process; the map is its visualization.
- **A lineage (an instance):** the shareable run record defined in `omai/lineages.py`: a pinned path through the artifact, identified by the hash of its `lineage` object alone.
- **Source:** a lineage's namespaced origin, a `scheme:ref` string inside the hash (`paper:...`, `doi:...`, `zotero:...`, `arxiv:...`). It is identity-bearing, so the same claim from the same source mints the same id while one paper's several results stay distinct records. Legacy top-level `source` objects on old records ride outside the hash forever and never re-mint an id.
- **Provenance:** a quantity instance's source reference, `source.ref`.
- **Derivation:** a node's upstream graph in the map.

## Shareable `#x=` fragments and permalinks

OpenMaterials provides templates and lineages; [MaterialsCodeGraph](https://materialscodegraph.com/) (a paid service from Da Vinci Labs, which also builds this site) stores experiments and runs simulations from lineages.

A lineage can be shared as a link on its own, with no store or server. The record is light and lineage-identified: its identity comes from its `lineage` field (a map node when known, else a template with its hyperparameters and setup values), and heavy artifacts are optional pointers to wherever the bytes are kept (for example MaterialsCodeGraph or Zenodo), never embedded. Because it is light, the whole record gzips into a `#x=` link fragment that opens in the playground's Lineage tab:

```
https://openmaterials.ai/play/#/play?tab=lineage&x=<gzipped record>
```

A committed value also has a canonical permalink, `/l/<lineage id>`, resolved at the edge by the site Worker (`infra/site`: the same `docs/` served as Cloudflare assets plus dynamic routes; everything else is static fallthrough). The permalink unfurls with the value's Open Graph card and redirects to the playground datasheet. An uncommitted bundle can be stored for a short link instead: **Copy short link** on the bundle view mints `<site>/s/<code>` (a public, rate-limited KV store on the Worker), which unfurls from the stored envelope and reopens the full datasheet page anywhere with no URL-length limit.

Each committed value also has a static page at `/i/<id>/`, built into `docs/i/` by `python -m omai.map_data` and served without the Worker. Its title reads `"{name}: {value} | OpenMaterials"`, matching the `/l/` Worker page. Its meta description states the value and its source. It lists the base node id (linked to `/map/#node=<node id>`), the material, the value with its uncertainty and units, the source, each condition in record order, and the record id, omitting empty fields. The same build writes `docs/sitemap.xml`: the pages listed in `SITEMAP_PATHS`, followed by one `/i/<id>/` per committed value in sorted id order. The fixed text lives in `VALUE_PAGE_TEXT` in `omai/map_data.py`.

## The plain datasheet viewer

Opening a share link renders a full-width, plain datasheet: a lineage is a data container, and OpenMaterials is the container's viewer, not a dashboard. Opening the Lineage tab without a record loads the committed Si diamond thermal conductivity value `f735a05c14db` (147 W/(m K), kALDo direct inversion), with links to the examples in `docs/examples/index.json`.

The datasheet shows:

- what the record is (kind, output map node, material, short lineage id);
- every lineage field as labelled key-values and a value-and-units table (node, `node_uid`, material and pinned configuration, template, hyperparameters, conditions, params, and execution metadata: code, version, container digest, runner, wall time, seeds);
- what the node means on the map (description, units, tier, and X -> Y inputs/output path);
- provenance (source ref and paper info);
- where heavy data lives (artifact pointers and mirror hosts as external links).

When the node is one MaterialsCodeGraph can compute (and the record is not a measurement), the datasheet offers a link to run the lineage on MaterialsCodeGraph alongside a Copy link that re-mints the `#x=` share URL. Using **paste another** (or dropping a `.json` file) validates the record client-side against the same light shape checks as `validate_light` without uploading or storing anything. The fragment uses the same gzip + base64url scheme as `record_to_fragment`, so CLI-generated and browser-generated links interoperate.

## Multi-lineage share envelopes

One link can carry several lineages via the share **envelope** (`omai/lineages.py`: `envelope`, `envelope_to_fragment`, `envelope_from_fragment`):

```json
{"v": 1, "doc": {...}, "lineages": [record, ...]}
```

`doc` holds shared document context (publication metadata for a parsed paper: `source` as a `scheme:ref` string, `title`, `authors`, `year`, `journal`, extras tolerated), and each member is an ordinary light record.

- **Dual read:** every legacy single-record fragment decodes, normalized to a one-element envelope with no `doc`; new encoders emit the envelope.
- **Stable member ids:** bundling never changes a member's id. The bundle receives a derived `bundle_id` (the sha256 of canonical JSON of `{"doc": doc-or-null, "ids": [member ids in order]}`). A member with no source of its own inherits `doc.source` at display time only, never into its hash.
- **URL length fallback:** when a minted link exceeds 8,000 characters, the playground states so and offers the envelope as a JSON download.

## Distance tab and cross-code agreement

The playground's **Distance** tab renders the `omdc` metric registry and the illustrative silicon zoo from `docs/data/distances.json` (emitted by `omai/distance_data.py`, skipped without the `distance` extras), with pairwise committed-configuration distances added as configurations land.

The [cross-code agreement page](https://openmaterials.ai/agreement/) groups committed instances by the physical question rather than by source: identical observable, material, and physical conditions, differing only in method or code. Both cross-code and theory-versus-experiment groups are badged.

View links also preserve state across tools: `/map/#node=<id>`, `/map-trace/#node=<id>` or `#from=<id>&to=<id>`, and `/play/`'s Share button.
