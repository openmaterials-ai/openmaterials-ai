# almaBTE Representation Scan (`scans/almabte.md`)

Upstream source is official release `almabte-v1.3.2.tar.gz` (`https://almabte.bitbucket.io/downloads/almabte-v1.3.2.tar.gz`, SHA-256 `06b072a35725d63c87b8705dad3101328c8eb4ab026b0da83797bc251ae2034d`, newest file dated 2018-10-19).

License is `Apache-2.0` per `LICENSE`, `NOTICE` (`Copyright 2015-2018 The ALMA Project Developers`) and the header of each source file. The bundled code in `external/` is Eigen (primarily MPL-2.0, with some BSD and LGPL-2.1 files per `COPYING.README`), base-n and randutils (MIT), and spglib 1.9.4 and gmock 1.7.0 (BSD-3-Clause).

Primary citation is J. Carrete et al., *Comput. Phys. Commun.* 220, 351-362 (2017), `doi:10.1016/j.cpc.2017.06.023`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (3)

| Node | UID | Served Unit | almaBTE Anchor |
|---|---|---|---|
| `VolumetricHeatCapacity` | `29e324b97f31...` | `J_per_m3_per_K` | `kappa_Tsweep` CSV `Cbulk[J/m^3-K]` (`1e27 * alma::calc_cv`, `src/kappa_Tsweep.cpp:417,506`) |
| `ThermalConductivity[bte_solver=rta]` | `d79d88d53266...` | `W_per_m_per_K` | `kappa_Tsweep` CSV `kappaRTA_*[W/m-K]` (`alma::calc_kappa`, `src/kappa_Tsweep.cpp:402,453`) |
| `ThermalConductivity[bte_solver=direct_inverse]` | `a369d33e9643...` | `W_per_m_per_K` | `kappa_Tsweep` CSV `kappaBTE_*[W/m-K]` (`alma::beyondRTA::calc_kappa`, `src/kappa_Tsweep.cpp:407-412,457`; note line-412 missing-comma header bug between `kappaRTA_zz` and `kappaBTE_zz`) |
