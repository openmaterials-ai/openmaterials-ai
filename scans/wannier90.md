# Wannier90 Representation Scan (`scans/wannier90.md`)

Upstream source is `wannier-developers/wannier90` tag `v4.0.4` at commit `3738c0cc953e177a495ea5001ff0f098097712fc` (2026-11-26, https://github.com/wannier-developers/wannier90/commit/3738c0cc953e177a495ea5001ff0f098097712fc).

License is `LGPL-2.1-or-later` per `CITATION.cff:16`, `LICENSE`, `README.md:46,107`, and `src/postw90/boltzwann.F90:5-9`.

Primary citation per `CITATION.cff:50-115` and `README.md:66-72` is G. Pizzi et al., *J. Phys.: Condens. Matter* 32, 165902 (2020), `doi:10.1088/1361-648X/ab51ff` (BoltzWann module: G. Pizzi et al., *Comput. Phys. Commun.* 185, 422-429 (2014), `doi:10.1016/j.cpc.2013.09.015`).

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged).

## Reused Nodes (3)

| Node | UID | Served Unit | Wannier90 Anchor |
|---|---|---|---|
| `ElectricalConductivity[carrier=electronic]` | `c4a81f649b39...` | `s_per_m` | `seedname_elcond.dat` (`src/postw90/boltzwann.F90:635-641`, `1/Ohm/m`, columns `xx, xy, yy, xz, yz, zz`) |
| `SeebeckCoefficient` | `80778c5d6cb9...` | `muv_per_k` | `seedname_seebeck.dat` (`boltzwann.F90:621,661-668`, `V/K` * `1e6`, general 3x3 matrix, not symmetric in general) |
| `ElectronicThermalConductivity` | `960b38ae04ec...` | `W_per_m_per_K` | `kappa_e = K - S * sigma * S * T` assembled from `seedname_kappa.dat` (Onsager `K`), `_seebeck.dat`, and `_elcond.dat` (`docs/docs/user_guide/postw90/boltzwann.md:60-71`) |

## Conventions checked at 3738c0c

The transport distribution is multiplied by `boltz_relax_time` in fs (`src/postw90/boltzwann.F90:1495`, default 10 fs per `docs/docs/user_guide/postw90/postw90params.md:1564-1569`). sigma, sigma*S, K and kappa_e scale linearly with tau, and S does not.

The transport distribution includes a spin degeneracy factor of 2 when `spinors = false` and 1 when `spinors = true` (`boltzwann.F90:1318-1319`). It is divided by the cell volume (`boltzwann.F90:1088-1092`), so for a 2D system with vacuum sigma and K depend on the vacuum thickness. `boltz_2d_dir` names the non-periodic direction, and S then uses the in-plane 2x2 inverse of sigma (`boltzwann.F90:425-445`, `boltzwann.md:17-24`).

Where det sigma = 0 the code writes S = 0 and issues a warning (`boltzwann.md:220-223`). That zero is a placeholder and is not served.

`boltz_bandshift` shifts the conduction bands rigidly after interpolation, and `scissors_shift` shifts them before (`postw90params.md:1694-1702`). Provenance records tau, spinors, `boltz_kmesh`, `boltz_2d_dir`, any band shift, mu and T.

Pizzi 2014 tests BoltzWann on the skutterudites CoSb3 and CoGe3/2S3/2 (arXiv:1305.1587 abstract). Pizzi 2020 describes the Wannier90 v3.0 additions (arXiv:1907.09788 abstract), and is not credited with v4.0.4 features.
