# index: the source registry

The index is the source registry that lives beside the map. Entries are
organized by source; each pins that source's coverage to a specific element
hash at a specific map version.

- `codes/`: one file per code representation, present now. Each
  `codes/<rep>.json` is `{representation, map_version, covers}`, where `covers`
  lists the nodes the code maps, each carrying the node uid, the code's API
  name, and its declared unit, sorted by node, and `map_version` is the store
  head at generation time (the version the coverage was computed against).
  A representation with registered releases also carries `aliases` (the
  registry row ids that name it) and `releases` (`{version, tag, commit,
  released, spdx, license_source}`, the licence read at the tag), projected
  from `docs/data/releases/<rep>.json`.
- `papers/`: hand-curated paper records (`papers/<slug>.json`, 11 present)
  pinning each paper's committed values and derivation formulas onto the map.
- `experiments/` arrives with its first entries later.

Files under `codes/` and this README are generated, never hand-edited: run
`python -m omai.index_data`.
