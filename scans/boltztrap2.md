# BoltzTraP2 Representation Scan (`scans/boltztrap2.md`)

Upstream source is `gitlab.com/sousaw/BoltzTraP2` tag `v26.11.5` at commit `c3144856a136b707ec7e3949273ab2482af23b7f` (2026-11-30, https://gitlab.com/sousaw/BoltzTraP2/-/commit/c3144856a136b707ec7e3949273ab2482af23b7f).

License is `GPL-3.0-or-later` per `pyproject.toml:17`, `LICENSE.txt` and the source headers (`BoltzTraP2/bandlib.py:15-18`).

Primary citation is G. K. H. Madsen, J. Carrete, and M. J. Verstraete, *Comput. Phys. Commun.* 231, 140-145 (2018), `doi:10.1016/j.cpc.2018.05.010`.

Map impact is zero new nodes and zero new edges (`map/log.jsonl`, `docs/data/graph.json`, and `docs/data/version.json` are unchanged). No operator spec is declared. The map's `compute_electronic_conductivity`, `compute_seebeck` and `compute_electronic_thermal_conductivity` edges are amset's momentum-relaxation-time solvers with dielectric, elastic and phonon inputs. `btp2 integrate` and `btp2 dope` apply one uniform relaxation time or mean free path (`interface.py:1572-1591,1637-1660`).

## Reused Nodes (3)

The three nodes serve the mean_window triple of `omai/electronic_transport/mean_window.py`, read from the full tensors of `<base>.condtens` or `<base>.dope.condtens`.

| Node | UID | Served Unit | BoltzTraP2 Anchor |
|---|---|---|---|
| `ElectricalConductivity[carrier=electronic]` | `c4a81f649b39...` | `s_per_m` | `tr(sigma)/3`, `.condtens` sigma columns (`io.py:2060-2061`), `sigma/tau0 * tau0` under the default `uniform_tau` |
| `SeebeckCoefficient` | `80778c5d6cb9...` | `muv_per_k` | `tr(sigma S)/tr(sigma)`, `.condtens` S columns (`io.py:2062`), `S = pinv(L11) L12` (`bandlib.py:830-831`), `* 1e6` |
| `ElectronicThermalConductivity` | `960b38ae04ec...` | `W_per_m_per_K` | `tr(K)/3 - T sigma S^2` with `K = kappa_e + T sigma S S`, `.condtens` kappae columns (`io.py:2063-2064`), open-circuit `kappa = L22 - T L11 S S` (`bandlib.py:832-838`) |

Each `.condtens` row is `Ef[Ry]`, `T[K]`, `N[e/uc]` and three 3x3 tensors flattened with `ravel(order="F")` (`io.py:2057-2064`). Counted from 0, sigma is columns 3-11, S 12-20 and kappa_e 21-29. The `.trace` file holds `trace/3` of S and kappa_e (`io.py:2001-2004`), which equals the triple only when S is isotropic, so it is refused.

`btp2 integrate` and `btp2 dope` offer `--tau` (`uniform_tau`, the default) and `--lambda` (`uniform_lambda`) only (`interface.py:1572-1591,1637-1660`). The model is read from the `.condtens` header, which labels columns 3 and 21 by it (`io.py:2033-2046`). Under `uniform_lambda` the sigma and kappae columns are per lambda0 (`io.py:2039-2042`). The `.condtens` kappae header there reads `W/(m*2*K)`, a misprint of the `W/(m**2*K)` in the `.trace` header (`io.py:1961`). The `custom_tau` header (`io.py:2043-2046`) applies only to Python calls after `BTPDOS` received a lifetime array per electron mode, one value per band and k point with the shape of `eband` (`bandlib.py:315-331`). Its columns carry a factor 1e-9 (`io.py:2046`) whose lifetime unit is not documented, so a `custom_tau` file is refused.

BoltzTraP2 divides by the full cell volume (`interface.py:376,630,787`) and accepts 2D systems (`fermisurface_2d.py:52-73`, `brillouin.py:113-117`). For a slab with vacuum, sigma and kappa_e depend on the vacuum thickness, so a slab is refused, as a 2D BoltzWann run is. `boltztrap2_mean_window` requires `periodic_directions` and serves only 3.

`btp2 interpolate` takes `-k/--kpoints` or `-m/--multiplier`, one of the two (`interface.py:1534-1550`). `btp2 dope` takes temperatures and doping levels in cm^-3 (`interface.py:1606-1620`). The DFT readers set `dosweight` to 2 for a non-spin-polarised run and 1 for a spin-polarised or noncollinear one (for example `dft.py:123-128`), and the conditions record the spin treatment.

The spin-channel files `<base>.up.condtens` and `<base>.dn.condtens` and their `.dope` versions (`interface.py:407,472,487-488,927-929`) are not served.

The triple satisfies the Onsager identities of `boltzmann-electronic-transport`, the PF identity and the Mahan-Sofo bound on zT for cubic, tetragonal, hexagonal, orthorhombic, monoclinic and triclinic transport windows (`tests/test_boltztrap2_representation.py`).
