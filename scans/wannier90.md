# Wannier90 Representation Scan (`scans/wannier90.md`)

Upstream source is `wannier-developers/wannier90` tag `v4.0.4` at commit `3738c0cc953e177a495ea5001ff0f098097712fc` (2026-11-26, https://github.com/wannier-developers/wannier90/commit/3738c0cc953e177a495ea5001ff0f098097712fc).

License is `LGPL-2.1-or-later` per `CITATION.cff:16`, `LICENSE`, `README.md:46,107`, and `src/postw90/boltzwann.F90:5-9`.

Primary citation per `CITATION.cff:50-115` and `README.md:66-72` is G. Pizzi et al., *J. Phys.: Condens. Matter* 32, 165902 (2020), `doi:10.1088/1361-648X/ab51ff` (BoltzWann module: G. Pizzi et al., *Comput. Phys. Commun.* 185, 422-429 (2014), `doi:10.1016/j.cpc.2013.09.015`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (3)

| Node | UID | Served Unit | Wannier90 Anchor |
|---|---|---|---|
| `ElectricalConductivity[carrier=electronic]` | `c4a81f649b39...` | `s_per_m` | `seedname_elcond.dat` (`src/postw90/boltzwann.F90:635-641`, `1/Ohm/m`, columns `xx, xy, yy, xz, yz, zz`) |
| `SeebeckCoefficient` | `80778c5d6cb9...` | `muv_per_k` | `seedname_seebeck.dat` (`boltzwann.F90:621,661-668`, `V/K` * `1e6`, full 9-component asymmetric matrix) |
| `ElectronicThermalConductivity` | `960b38ae04ec...` | `W_per_m_per_K` | `kappa_e = K - S * sigma * S * T` assembled from `seedname_kappa.dat` (Onsager `K`), `_seebeck.dat`, and `_elcond.dat` (`docs/docs/user_guide/postw90/boltzwann.md:60-71`) |
