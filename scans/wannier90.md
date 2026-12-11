# Wannier90 Representation Scan (`scans/wannier90.md`)

Upstream source is `wannier-developers/wannier90` tag `v4.0.4` at commit `3738c0cc953e177a495ea5001ff0f098097712fc` (2026-11-26, https://github.com/wannier-developers/wannier90/commit/3738c0cc953e177a495ea5001ff0f098097712fc).

License is `LGPL-2.1-or-later` per `CITATION.cff:16`, `LICENSE`, `README.md:46,107`, and `src/postw90/boltzwann.F90:5-9`.

Primary citation per `CITATION.cff:44-115` and `README.md:66-72` is G. Pizzi et al., *J. Phys.: Condens. Matter* 32, 165902 (2020), `doi:10.1088/1361-648X/ab51ff` (BoltzWann module: G. Pizzi et al., *Comput. Phys. Commun.* 185, 422-429 (2014), `doi:10.1016/j.cpc.2013.09.015`).

Map impact is zero new nodes, zero new edges and no identity change. Three `edit_meta` records in `map/log.jsonl` (2026-12-11) generalise the descriptions of the three reused nodes so they name both producers, amset and Wannier90 BoltzWann. Descriptions are metadata, not identity (`omai/operator/identity.py:9`), so every uid is unchanged and only the map version moves.

## Reused Nodes (3)

| Node | UID | Served Unit | Wannier90 Anchor |
|---|---|---|---|
| `ElectricalConductivity[carrier=electronic]` | `c4a81f649b39...` | `s_per_m` | `seedname_elcond.dat` (`src/postw90/boltzwann.F90:635-641`, `1/Ohm/m`, columns `xx, xy, yy, xz, yz, zz`, trace/3 served) |
| `SeebeckCoefficient` | `80778c5d6cb9...` | `muv_per_k` | `seedname_seebeck.dat` (`boltzwann.F90:497-503,661-668`, `V/K` * `1e6`, general 3x3 matrix written row by row, trace/3 served) |
| `ElectronicThermalConductivity` | `960b38ae04ec...` | `W_per_m_per_K` | trace/3 of `kappa_e = K - T S^T sigma S` from the full tensors in `seedname_kappa.dat` (zero-field `K`), `_seebeck.dat` and `_elcond.dat` (`boltzwann.md:45-71`, `boltzwann.F90:675-683`) |

## Conventions checked at 3738c0c

The transport distribution is multiplied by `boltz_relax_time` in fs (`src/postw90/boltzwann.F90:1495`, default 10 fs per `docs/docs/user_guide/postw90/postw90params.md:1564-1569`). sigma, sigma*S, K and kappa_e scale linearly with tau, and S does not.

The transport distribution includes a spin degeneracy factor of 2 when `spinors = false` and 1 when `spinors = true` (`boltzwann.F90:1318-1319,1390,1446-1458`). A collinear spin-polarised run is two spin-channel Wannierisations, each with the factor 2. A value from one channel is not the physical tensor and is not served. It is divided by the cell volume (`boltzwann.F90:1088-1092`), so for a 2D system with vacuum sigma and K depend on the vacuum thickness. `boltz_2d_dir` names the non-periodic direction, and S then uses the in-plane 2x2 inverse of sigma (`boltzwann.F90:416-458`, `boltzwann.md:17-24`).

Where det sigma = 0 the code writes S = 0 and issues a warning (`boltzwann.md:220-223`). That zero is a placeholder and is not served.

`boltz_bandshift` shifts the conduction bands rigidly after interpolation, and `scissors_shift` shifts them before (`postw90params.md:1694-1702`). `boltz_tdf_smr_fixed_en_width` defaults to 0 eV, and a width below twice `boltz_tdf_energy_step` leaves the TDF unsmeared (`postw90params.md:1619-1634`).

All three nodes record one condition set: the reduction (trace/3), mu (eV), T (K), `boltz_relax_time` (fs), `boltz_kmesh` or `boltz_kmesh_spacing`, `boltz_tdf_energy_step`, `boltz_tdf_smr_type`, `boltz_tdf_smr_fixed_en_width`, `spinors`, `boltz_2d_dir`, `boltz_bandshift` or `scissors_shift` with `num_valence_bands`, `num_wann`, the `dis_win` and `dis_froz` windows, and the DFT code, version, functional and k-mesh.

Pizzi 2014 tests BoltzWann on the skutterudites CoSb3 and CoGe3/2S3/2 (arXiv:1305.1587 abstract). Pizzi 2020 describes the Wannier90 v3.0 additions (arXiv:1907.09788 abstract), and is not credited with v4.0.4 features.

## Served scalar and open-circuit kappa_e

Each node is a scalar, and the map serves trace/3 of each tensor, the same reduction as amset's `tensor_average`. `_kappa.dat` holds the zero-field `K` (`boltzwann.F90:675-683`). With `J = sigma (E - S grad T)` and `J_Q = T sigma S E - K grad T` (`boltzwann.md:45-53`), `J = 0` gives `kappa_e = K - T S^T sigma S` as a full tensor. S is a general matrix, `S = -sigma^-1 X` (`boltzwann.F90:490-496`), so the order and the transpose matter. `boltzwann.md:66-67` writes `K - S sigma S T` without the transpose, which differs for a general S. `_sigmas.dat` holds `X = -sigma S`, the integral without the electron-charge sign (`boltzwann.F90:479,496,555`), and is not used. If it is, `kappa_e = K - T X sigma^-1 X`, which does not depend on that sign. The served kappa_e is trace/3 of the full tensor, not a formula applied to the traces.

## Operators

No operator spec is declared. The map's `compute_electronic_conductivity`, `compute_seebeck` and `compute_electronic_thermal_conductivity` edges are amset's momentum-relaxation-time solvers, with the dielectric tensor, elastic constants and phonon frequencies as inputs and BoltzTraP2 interpolation (`omai/electronic_transport/operator/edges.py:132-205`). BoltzWann uses one constant relaxation time on Wannier-interpolated bands (`boltzwann.F90:1493-1495`). The three node descriptions now name both producers.
