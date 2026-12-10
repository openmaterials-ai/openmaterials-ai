# eOn Representation Scan (`scans/eon.md`)

Upstream source is `TheochemUI/eOn` tag `v3.7.1` at commit `74f19102dc215926e549d5a9cdd19b938c884744`.

License is `BSD-3-Clause` per `LICENSE` and `CITATION.cff` (eOn Development Team).

Primary citation per `CITATION.cff` and `Readme.org` is R. Goswami, S. Chill, R. Terrell, G. Henkelman, et al., *TheochemUI/eOn* (v3.7.1), Zenodo (2026), `doi:10.5281/zenodo.18529495`. Method papers are R. Goswami, `arXiv:2510.21368` (2025) and, for NEB, R. Goswami, M. Gunde and H. Jonsson, *Front. Chem.* 14, 1807063 (2026), `doi:10.3389/fchem.2026.1807063`. Original code paper is S. T. Chill et al., *Model. Simul. Mater. Sci. Eng.* 22, 055002 (2014), `doi:10.1088/0965-0393/22/5/055002`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (3)

| Node | UID | Served Unit | eOn Anchor |
|---|---|---|---|
| `Structure` | `db1df71467f5...` | opaque | `pos.con` (input), `reactant.con`, `saddle.con`, `product.con` (`ProcessSearchJob.cpp:509-529`), `neb.con` (`NudgedElasticBandJob.cpp:302`) |
| `MigrationBarrier` | `c59c8d2bc372...` | `ev` | `results.dat` `barrier_reactant_to_product` (`ProcessSearchJob.cpp:435,500`) or solid-state NEB `max image{i}_energy` (`NudgedElasticBandJob.cpp:279-289`) |
| `ReactionBarrier[construction=neb_mep]` | `c922f2cfe105...` | `ev` | `max over i = 1..images` of `results.dat` `image{i}_energy` (`NudgedElasticBandJob.cpp:279-289`), equal to `neb.dat` energy column maximum |
