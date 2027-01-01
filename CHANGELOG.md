# Changelog

Changes to the `openmaterials-ai` package, its record format and the ids it
mints, for consumers. Versioning follows docs/specs/library-contract.md ("Versioning"). Before 1.0
an identity change takes the minor version, and this file lists every re-keyed
id.

## Unreleased

- A new domain `omai.thermoset_continuum` adds 20 typed continuum quantities and 18 operators (5 native SymPy closed forms and 13 external-solve edges) covering thermoset chemo-rheology, DMA viscoelasticity (`dma_mode` in `tensile`, `flexural`, `shear`), classical laminate stiffness and CTE, and laser flash thermal diffusivity metrology, plus 3 core dimensions (`DYNAMIC_VISCOSITY`, `SPECIFIC_ENERGY`, `SPECIFIC_HEAT_CAPACITY`), 8 units, and 14 quantity tags. No existing node or edge uid moves.
- `docs/data/releases/openmaterials-ai.json` registers 0.11.0 (tag v0.11.0, commit 304b82d9), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.11.0. The openmaterials-ai brief and code page install `openmaterials-ai==0.11.0`. No id changes.

## 0.11.0

Every consumer pins `openmaterials-ai==0.11.0`. No id is re-keyed. The minor version follows the versioning rule in docs/specs/library-contract.md: the module `omai.device_thermal` is new, and the map gains two nodes, two edges, the dimension POWER_DENSITY and the `transport_model` value `fourier`.

- FillerVolumeFraction's description states the dilute-loading assumption of the Nan formula (non-interacting, well-dispersed inclusions, no percolation) and drops the uncited range [0, 0.25). The filler_volume_fraction quantity tag and the caption of the composite-kappa plot on /plots/ drop the same range. No upper bound on the filler fraction is proved or cited, so an engine that serves the formula sets its own limit. One edit_meta record (417). No uid moves. The graph version moves from `134658bfa81a` to `0b0aec11503d`, the lineage version from `fc0e4fa29c02` to `c64f946a9e6f` and the share snapshot from `e6aa4a40f57d` to `652ba306a228`. The packaged kaldo request is re-minted (`2072d64acde0` to `6f69879813a8`).
- `docs/data/releases/openmaterials-ai.json` registers 0.10.0 (tag v0.10.0, commit d2bbf357), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.10.0. The openmaterials-ai brief and code page install `openmaterials-ai==0.10.0`. No id changes.
- A new domain `omai.device_thermal` gives the steady temperature of a device under its heat sources. VolumetricHeatSource (`volumetric_heat_source`, W/m^3, Sources tier) comes from provide_volumetric_heat_source. DevicePeakTemperatureRise[transport_model=fourier] (`device_peak_temperature_rise`, K, new Device thermal tier) comes from solve_steady_heat_conduction[transport_model=fourier] over ThermalConductivity, InterfaceConductance and VolumetricHeatSource: div(kappa grad T) + q_V = 0, T = T_sink on the sink face, no heat flux through the other faces, and a heat flux G times the temperature jump across each interface. The rise is max T - T_sink. The conductivities do not depend on temperature, so the problem is linear and the rise does not depend on T_sink, which is a condition only, as are the device file and the sink face. The formula is an opaque function of the inputs, so the edge is not sympy-executable and the executor routes it to an external solve. The fenicsx_fem engine evaluates it by finite elements. A measured rise belongs on a neutral DevicePeakTemperatureRise, which is added with its first producer and does not move this node's uid. The core gains the dimension POWER_DENSITY (1,-1,-3,0,0,0,0), the unit `W_per_m3`, two quantity tags and the `transport_model` value `fourier`. InterfaceConductance's description now covers any interface between two solids. Its uid does not move. Records 412 to 416 are four additions and one edit_meta. They supersede nothing, so no existing node or edge uid moves. The graph version moves from `08722e96615d` to `134658bfa81a`, the lineage version from `0f7c0e88e2f7` to `fc0e4fa29c02` and the share snapshot from `b4feeca8c1b3` to `e6aa4a40f57d`. The packaged kaldo request is re-minted (`1a9b648cfb8e` to `2072d64acde0`). No committed value moves.

## 0.10.0

Every consumer pins `openmaterials-ai==0.10.0`. No id is re-keyed. The minor version follows the versioning rule in docs/specs/library-contract.md: the module `omai.molecular.evaluate` is new, and the map gains four nodes, four edges and the label key `approximation`.

- The openmaterials-ai entry in the code credits (`omai/representation/credits.py`) cites "Da Vinci Labs, openmaterials.ai: an open map of materials physics (CITATION.cff), the openmaterials-ai package (software)" with the concept DOI 10.5281/zenodo.25167524, which resolves to the newest version. The code page and `docs/data/codes.json` follow. No node, edge or version id moves.
- `docs/data/releases/openmaterials-ai.json` registers 0.9.0 (tag v0.9.0, commit 278b74e2), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.9.0. The openmaterials-ai brief and code page install `openmaterials-ai==0.9.0`. No id changes.
- The molecular domain gains gas-phase thermochemistry. Four nodes, each with its producing edge. IdealGasMolarHeatCapacityP (`ideal_gas_molar_heat_capacity_p`, J/(K mol)) comes from rrho_ideal_gas_heat_capacity over MolecularFrequency and Temperature, C_p = N_A k_B (c_ext + sum_m x_m^2 e^{x_m}/(e^{x_m} - 1)^2) with x_m = h nu_m/(k_B T) and c_ext = 5/2 for an atom, 7/2 for a linear molecule and 4 for a nonlinear one, scheme `approximation: harmonic`. Its labeled variant IdealGasMolarHeatCapacityP[approximation=qrrho] comes from rrho_ideal_gas_heat_capacity[approximation=qrrho], which replaces each mode term c_m by w_m c_m + (1 - w_m)/2 with w_m = 1/(1 + (nu0/nu_m)^4), the temperature derivative of the quasi-RRHO enthalpy of Li and Head-Gordon (J. Phys. Chem. C 119, 1840 (2015)) with Grimme's damping (Chem. Eur. J. 18, 9955 (2012)). The weight does not depend on T. A new label key `approximation` (value `qrrho`) keeps the two Cp nodes apart. The geometry is a condition of every Cp value and nu0 of every quasi-RRHO value. InfraredIntensity (`infrared_intensity`, per mode m, km/mol) comes from compute_infrared_intensities over Structure, Potential and MolecularFrequency, scheme `method: dipole_derivative`. The mode index m aligns each intensity with its frequency. MolecularReactionEnthalpy (`molecular_reaction_enthalpy`, kJ/mol per mole of reaction as written) comes from compute_molecular_reaction_enthalpy over TotalEnergy, MolecularFrequency and Temperature, scheme `method: rrho_enthalpy_difference`. Species with an imaginary mode are refused, not inverted. Records 404 to 411 are three contributions: the two Cp nodes with their edges, the IR pair and the reaction-enthalpy pair. They supersede nothing, so no existing node or edge uid moves. The dimensional gate proves both Cp edges. A new dimension LENGTH_PER_MOLE carries the IR intensity, with units `m_per_mol` and `km_per_mol`. `omai.molecular.evaluate.cp_table(frequencies_cm, temperatures_K, *, geometry, nu0_cm=50.0)` is new public API, moved from MaterialsCodeGraph. It returns the harmonic, quasi-RRHO and classical Cp(T) curves and `n_modes`. Its nonlinear curves reproduce the platform's values. An atom now takes 5R/2 and a linear molecule 7R/2, where the platform added 4R for every species. Tests check H2O and CO2 against the NIST-JANAF tables to 0.5%. Two representations cover the nodes: `xtb` (GFN2-xTB normal modes, IR intensities and reaction enthalpies built from the TOTAL ENERGY and the RRHO terms of the modes, `omai/molecular/representation/xtb.py`) and `openmaterials-ai` (the RRHO evaluator of both heat capacities). The older xtb specs on MolarHeatCapacity and ReactionEnergy stay registered for the committed July 2026 records, are not re-keyed and now say which molecular node supersedes them. The graph version moves from `ef7dc10319b3` to `08722e96615d`, the lineage version from `4e3fe1491f0e` to `0f7c0e88e2f7` and the share snapshot from `3bd847ebb350` to `b4feeca8c1b3`. The packaged kaldo request is re-minted (`f62895c223b2` to `1a9b648cfb8e`). No committed value moves.

## 0.9.0

Every consumer pins `openmaterials-ai==0.9.0`. No id is re-keyed. The minor version follows the versioning rule in docs/specs/library-contract.md: `omai.map_data` gains the public names `operator_latex` and `merged_symbols`, the module `omai.csp` is new, `omai.plot_bindings.sweep_curves` drops its `x_keys` parameter, and a sweep binding gains the field `x.conditions` (plot_bindings schema_version stays 4). The map stays at graph_version `ef7dc10319b3` and lineage version `4e3fe1491f0e`. The latest share snapshot moves from `0ec7a1daf7a2` to `3bd847ebb350`. The 0.9.0 wheel's packaged `omai/data/registry.json` registers 0.8.0 and predates its own tag, so it reports 0.9.0 unregistered. The post-tag registration commit registers 0.9.0 in the repository and in the next wheel.

- `CITATION.cff` states its licence as the single SPDX string `Apache-2.0` and names the data licence, CC-BY-4.0 for map/, docs/data/, index/ and omai/data/, in its message. Zenodo refused the list `[Apache-2.0, CC-BY-4.0]` ("Not a valid string.") and did not archive v0.8.0. The author is the entity Da Vinci Labs. No id changes.
- The map shows an identity operator as output = input. `resolve_thermal_conductivity` and `resolve_effective_conductivity` wrote their formula as `sp.Eq(k, k)`, which sympy evaluates to True, so the ThermalConductivity node and both formula bindings printed `\text{True}`. `omai.map_data.operator_latex` now prints `{\kappa}_{\alpha,\beta} = {\kappa^{\mathrm{dinv}}}_{\alpha,\beta}` and `{\kappa}_{\alpha,\beta} = \kappa_{c} \delta_{\alpha \beta}`. The formula itself is unchanged, so no edge id, uid, formula fingerprint or map version moves. A new share snapshot carries the corrected text, and earlier snapshots stay as written.
- Each sweep binding names the conditions that set its x in `x.conditions`, and `sweep_curves(runs, plot)` no longer takes `x_keys`, so a caller cannot widen the list. A Temperature x has exactly `["temperature_K", "T"]`, `dft.energy-volume` has `["cell_volume_a3"]`, `materials.composite-kappa` `["f"]`, `materials.cure-tg` `["hold_time_s", "CureConversion"]` and `device.vset-barrier` `[]`. The keys leave the join key, and for a source or Structure parameter x the first one a run states is read as x. A derived x is never read from them. The build refuses a sweep without the list, a list on a y axis or on another relation, and a Temperature list other than the pair. The schema stays at 4 with `conditions` an optional axis field, and only the 12 sweep bindings change. Each replica mean is now a plain sum in run order, so Python 3.11, 3.12 and JavaScript give the same bits: ten replicas of 0.1 give 0.09999999999999999, where 3.12's `sum()` gave 0.1. Every unplaced reason keeps its words.
- `omai.csp` builds and checks the site's Content-Security-Policy-Report-Only header. It hashes every inline executable script under docs/ and the site Worker's constant inline scripts with SHA-256, and writes `infra/site/src/csp.js`. Its public functions are `sha256_csp_hash`, `audit_html_tree`, `build_csp_policy`, `render_worker_csp_module` and `main`. Run `python -m omai.csp` from a repository checkout to regenerate the file, or `python -m omai.csp --check` to verify it. No id changes.
- `docs/data/releases/openmaterials-ai.json` registers 0.8.0 (tag v0.8.0, commit 882baad1), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.8.0. The openmaterials-ai brief and code page install `openmaterials-ai==0.8.0`. No id changes.

## 0.8.0

Every consumer pins `openmaterials-ai==0.8.0`. The minor version follows README "Versioning": three MD heat-current edges are re-keyed for extensive heat current (`contract_kappa[transport_model=green_kubo]`, `contract_kappa[transport_model=nemd]`, `compute_heat_current`), four committed value ids move (detailed below), and new public names are added (`omai.cli` and the `omai` console script, `omai.derived`, `omai.plot_bindings` schema 4 with 24 bound plots, `omai.summary_export`, datasets as evidence with `omai.tools.register_dataset` and `omai.tools.nep_prediction_input`, and 17 new code representations bringing the catalog from 33 to 50 codes). The map moves from graph_version `8491d0b6ad04` to `ef7dc10319b3`, the lineage version from `808a954e386e` to `4e3fe1491f0e`, and the latest share snapshot from `b854d4951869` to `0ec7a1daf7a2`. The packaged kaldo external-solve request moves from `ba921e7c1086` to `f62895c223b2`, and its `lineage_id` (`f64affbf549a`) is unchanged. The 0.8.0 wheel's packaged `omai/data/registry.json` registers 0.7.0 and predates its own tag, so it reports 0.8.0 unregistered until the post-tag registration commit.

- OpenMaterials GTM site, explorer, playground, and codes polish (PRs #298-#303):
  - Styled all 90 `/i/<id>/` canonical value pages and Worker `/l/` and `/m/` error pages with the shared site shell, upgraded vendored KaTeX to 0.16.47, removed dead `docs/map-lab/`, fixed `CITATION.cff` and `NOTICE`, and added `<>"` XSS validation tests.
  - Rebuilt the `/map/` explorer around a 4-control toolbar, visible search results dropdown, Back/Forward history (`history.pushState`), physics-first inspector drawer, and clickable `/agreement/` rows.
  - Repaired `/play/` deep-link routing, added one-click Esfarjani 2011 (Si) demo and PDF relay disclosure on Learn, expanded `MCG_COMPUTABLE` to 52 nodes, and made the Distance tab full-width.
  - Tightened the homepage (`/`) with `docs/data/summary.json`, unified full-bleed header, `/governance/` page, and `/s/` `og:image` tags in the Worker.
  - Extracted shared `docs/assets/code-page.css` across all 50 code pages, launched the `/plots/` catalog of all 24 bound plots, and linked all 50 live MaterialsCodeGraph benchmarks on `/codes/qe/` and `/codes/gpumd/`.
- Packaging, CLI, docs, and repo hygiene (PR #299):
  - Added unified `[project.scripts]` CLI entrypoint `omai = "omai.cli:main"` (`omai info`, `omai resolve`, `omai plots`, `omai validate`, `omai build`), plus PyPI metadata (`[project.urls]`, `classifiers`, `keywords`) in `pyproject.toml`.
  - Rewrote `README.md` into a concise front page with `pip install openmaterials-ai`, verified live counts (`50 codes`, `137 quantities`, `134 operators`, `90 values`, `13` per-domain packages), and moved deep technical contracts into `docs/specs/` (`lineage-and-sharing.md`, `lean-layer.md`, `plot-bindings.md`, `library-contract.md`), guarded by `tests/test_readme_counts.py`.
  - Fixed stale counts and docs drift across `PRODUCT.md`, `CONTRIBUTING.md`, `docs/llms.txt` (compacted Lean summary + added `plot_bindings.json`), `index/README.md` (`omai/index_data.py`), `experiments/silicon_tersoff/README.md`, `omdc/README.md`, `docs/data/briefs/openmaterials-ai.json` (+ `docs/codes/openmaterials-ai/index.html`), and `docs/openmaterials.tex` (+ fixed the KaTeX text-mode `\AA` probe in `omai/doc_html.py` and `docs/document/index.html`).
  - Fixed `tests/distance/conftest.py` crashing pytest when optional distance extras are absent, fixed `examples/distance_quickstart.py` header and missing-extra guard, removed duplicate key in `omai/refs_export.py:93`, cleaned up duplicate import in `tests/test_dimcheck.py:89`, and improved missing-Physlib error reporting in `omai/formula_bindings.py`.
- `sweep_curves` fails closed in two more cases. A recorded x that is not a finite number no longer falls back to a condition, and a recorded Temperature at or below 0 K is unplaced with the reason "Temperature at or below 0 K". The README drops a sentence that said naming a seed key in `x_keys` joins seeds as replicas. A run without the x key would have taken its seed as x.
- Sweep join follow-ups. String order in the canonical JSON key, for object keys and for curves, is now UTF-16 code units, the order of JavaScript's `Object.keys().sort()`, so a mirror built on the default sort agrees. Before, it was code point order, which differs only above U+FFFF. A condition holding an integer no double can hold gives the reason "a condition holds a number no double can hold", and an object key that is not a string leaves the run unplaced instead of raising TypeError. A recorded Temperature at or below 0 K is refused, as the condition path already refused one. The temperature pattern in `omai.derived` uses the ASCII classes `[0-9]` and `[ \t]` and must match the whole string, so fullwidth or Arabic-Indic digits, other Unicode spaces and a trailing newline no longer read as kelvin. No committed record or generated file changes. An integer temperature too large for a double is refused instead of raising OverflowError. `omai.map_data._js_number` is now `js_number`, and its docstring names both uses. The Worker's /l/ value page and source listing name the site icons, as the /i/ pages do.
- `build_instances` refuses a `lineage.values.uncertainty` that is not a JSON number or null, by the same rule as the value. An integer too large for a double, which JavaScript reads as Infinity, now reads as a non-finite number in the error instead of raising OverflowError. The value pages at `docs/i/<id>/` name the site icon, `/assets/favicon.svg`, and the touch icon, so a browser no longer asks for `/favicon.ico`.
- `build_instances` refuses a record whose `lineage.values.value` is not a JSON number or null, as `omai/schema.py` already states. A boolean, string, array or object is refused, and so are NaN and the infinities that `json.loads` accepts. The error names the file and the type. The 90 committed values are numbers, and `instances.json` is unchanged. The value-page title test no longer requires every committed title to be distinct. It requires that records with a different name or value get different titles.
- Two sweep plots join the bindings, 24 in all. `md.kappa-temperature-gk` draws the Green-Kubo conductivity, the mean of the diagonal in W/(m K), against temperature in K on log axes, for `contract_kappa[transport_model=green_kubo]`. `md.interface-conductance-temperature` draws the NEMD interface conductance in MW/(m^2 K) against temperature in K on linear axes, for `contract_interface_conductance[transport_model=nemd]`. Each `why` states that classical MD fills every mode with k_B T, so the values carry no quantum statistics below the Debye temperature (about 645 K for Si). The G(T) text states that each run holds delta_T_K fixed (60 K on the live engine), so delta_T/T changes along the curve, and that lead length and cross-section split curves. Neither plot cites a figure yet. `sweep_curves(runs, plot, x_keys=())` joins the runs of a sweep into curves. Runs share a curve when they share the material, the code's name and every condition except those that set x and, under a mean-of-diagonal y, a `component` of `mean_diagonal`. Numbers compare by value at every depth, through a canonical JSON that also orders the curves. Runs at one x are replicas, and a line needs 2 distinct x. The README states the rule for callers to mirror. The schema stays at 4, and no id changes.
- Value pages. `docs/i/<id>/index.html` no longer redirects to the datasheet. The meta refresh, the `location.replace` script and the `<noscript>` link are gone. Each of the 90 pages now carries a meta description equal to its og:description, loads `/assets/site.css`, takes the title and og:title "{name}: {value} | OpenMaterials", unique across the 90 pages, and gives the name as a heading, the paragraph the `/l/` Worker page shares byte for byte, a field list (Property as the base node id, linked to `/map/#node=<full node id>`, Material, Value with uncertainty and units, Source as kind and ref, Conditions in the record's order, Record), a fixed paragraph on the map and its CC BY 4.0 licence, an ordinary "Open the datasheet" link to `/play/#id=<id>`, and a paragraph that opens with a MaterialsCodeGraph link to `https://materialscodegraph.com/?ref=omai-value#hero-connect`. A row whose field is empty is left out, so no page prints None or null. Every field is HTML-escaped. `write_sitemap` writes `docs/sitemap.xml` after the value pages: the 64 hand-listed URLs, now `SITEMAP_PATHS` in `omai/map_data.py`, in their old order, then one `/i/<id>/` per committed value in sorted id order, 154 URLs in all. The fixed text lives in one constant, `VALUE_PAGE_TEXT`. The `/l/<id>` Worker page in `infra/site/src/resolve.js` takes the same title. No id changes.
- Derived records close two limits of the derived_from check. The inputs of a derived record that carry a configuration uid must agree, the output must carry that uid, and none when no input carries one. Before, an output could name a uid that no input carried. `contract_power_factor` and `contract_zt` now carry `one_electronic_run` in `omai/data/derived_reductions.json`, and each entry lists its `electronic_inputs`. A run is named by a record's `simulation` backref, else by its `source.ref`, which must be a non-empty string. `omai.derived.electronic_runs` follows `derived_from` through those slots: sigma and S under the power factor, kappa_e under the total. A ZT whose power factor and total trace to two runs is refused, and so is a power factor whose sigma and S come from two runs. A record without `derived_from` is its own run. The 90 committed records carry no `derived_from`, and `instances.json` is unchanged. The derived value is still not recomputed from its inputs. No id changes.
- Map records 400 to 403 correct four descriptions by edit_meta. compute_bulk_modulus_eos states that its curvature equals the elastic bulk modulus only when pressure strains the cell isotropically, as in a cubic crystal. A non-cubic cell gives the Reuss bound with the shape relaxed at each volume and the Voigt bound under uniform scaling, from the stress-free cell, with relaxed-ion or clamped-ion constants as the scan treats the ions. It says the elastic edge's formula is K_V, that pymatgen and mat-elasticity serve the Hill mean as provenance, and that no route yet gives K_R. The value is the static-lattice K_0 at 0 K. ElectricalConductivity[carrier=electronic], SeebeckCoefficient and ElectronicThermalConductivity name BoltzTraP2 beside amset and BoltzWann as producers of the mean_window triple, with its refusals of the .trace file, custom_tau runs, slabs and single spin channels. The GPUMD notes give the 11 columns of hac.out and the 5 of kappa.out, the same at the registered v3.9.5 and v5.9.1 and anchored at v4.7, all from the potential part of J, and note that kappa.out divides by |F_e|, so a column is kappa only for a positive driving component. No uid moves and instances.json is unchanged.
- `omai.tools.nep_prediction_input` checks the length of a nep.txt. It computes the descriptor dimension, the ANN and descriptor weight counts, the q-scaler count and the flexible-ZBL tail from the header as GPUMD v4.7's calculate_parameters does (parameters.cu:201-234), refuses a file whose value-line count differs, and takes the zbl.in values at the computed offset. A first line without a type count, a blank or malformed header line, a value line with two tokens and a header with no weights now raise NepInputError instead of IndexError or a misread. No id moves.
- Datasets join the evidence kinds. A `dataset` record under `docs/data/datasets/` registers a labelled structure set. Its uid is the sha256 of the one file the reading code reads, and it states the name, format, citation, elements, frame and atom counts, licence, provenance with the reference method, and a label block `{reader, energy, forces, virial?, stress?}`, each label the name in the file, one the reader's rule matches under ASCII case folding (`omai.evidence.LABEL_RULES`, GPUMD v4.7 for now). The reader fixes the units. A dataset record carries no `aliases`. A lineage cites a dataset under `omai.evidence.DATASET_KEYS`, a table apart from `CITATION_KEYS`: `heldout_set_sha256` on PotentialForceFitError and `structure_set_sha256` on Forces. `CITATION_KEYS`, the registry's `citation_keys` and the bound table in `private-members.js` do not change. The registry gains the tables `dataset` (empty) and `dataset_keys`. The lineage validators and `unregistered_for` resolve a dataset key as kind `dataset`, and an unregistered dataset is listed in `unregistered` with kind `dataset`, which makes the record private. `private_reasons` and `private-members.js` give the reason `conditions.<key>` with kind `dataset` for a dataset key whose uid the registry does not hold, and refuse a registry without `dataset` and `dataset_keys` or with another `dataset_keys`. `omai/vectors/private.json` gains 15 cases and 6 refused registries, and its fixture registry gains the two tables. The Python and node tests also check that a registry with its key tables' nodes reordered gives the same reasons up to order, and the node test checks the published `dataset_keys` against the vectors'. No existing case changes its reasons. A site predicate from before this change accepts the new registry and gives every existing case the same reasons. It reads no dataset key, so it marks a dataset record private only through its `unregistered` entry. A model record may state `training_set_sha256`, a dataset uid the registry must hold. `python -m omai.tools.register_dataset` reads a GPUMD extended XYZ file as GPUMD v4.7 reads it (bytes, lines on `\n`, ASCII tokens, reading stopped at the first blank line where a count is expected), refuses a file GPUMD would read differently or not at all, checks the counts, the labels and the sha256, and writes the record. No dataset is registered. The GPUMD Forces and force fit-error notes cite the set and the model by these keys. nep.txt is the only model file. The prediction route's nep.in is written from nep.txt line by line, as the notes spell out at v4.7: `version`, `model_type`, `charge_mode` and `type` from the first header line, `zbl` and `use_typewise_cutoff_zbl` from the zbl line, `cutoff` from the cutoff line without its two neighbour counts, `n_max`, `basis_size` and `l_max` copied, `neuron` from the ANN line, then `prediction 1`, in that order, since GPUMD refuses a cutoff line before the type line. `charge_mode` takes 1 to 3. A plain ZBL header whose inner cutoff is not half its outer one in float32 is refused, since nep.in cannot state it. `python -m omai.tools.nep_prediction_input` writes the two files from a nep.txt. For flexible ZBL (`zbl 0 0`) the nep.in states `zbl 2` and a zbl.in holds the ZBL values at the end of nep.txt, and a zbl.in beside any other model is refused. Any other nep.in is refused. The code_api text of GPUMD's four entries changes. The sha256 of that zbl.in is the condition `zbl_sha256` of a flexible-ZBL evaluation only, and the training nep.in is model provenance. The README defines the parity reference as the labels of the dataset the y record cites and the `requires` fact as the record citing `structure_set_sha256`. It states the pairing rule (equal set hashes, equal `potential_sha256`, equal `zbl_sha256` or both absent, equal row counts, GPUMD columns 1-3 and 4-6) and drops the claim that the `%g` rows reproduce GPUMD's float32 RMSE to about 1e-6. No id moves.
- The MD heat current is extensive. `compute_heat_current` writes J = sum_i E_i v_i + sum_i W_i v_i in energy times velocity (W m), with no 1/V. That is the dimension its HeatCurrent field declares and the current LAMMPS compute heat/flux writes. GPUMD's compute_hac and compute_hnemd use its potential (virial) part. The edge divided by the cell volume and wrote a flux in W/m^2 into that field. Green-Kubo now reads kappa = (1/(V kB T^2)) int <J(0) J(tau)> dtau. Direct NEMD reads kappa = -<J>/(V_region gradT), with J summed over the atoms between source and sink and V_region their volume. The cell volume does not serve there, because in a periodic box the two halves carry opposite flux and the whole-cell current averages to zero. The HNEMD form <J>/(T V F_e) of Fan et al., Phys. Rev. B 99, 064308 (2019), was already right for an extensive J and keeps its id `c3e43a0416eb`. Three edges move by an `add_edge` plus a `supersede` record each (records 389-394): `contract_kappa[transport_model=green_kubo]` from `89d2d05c87fb` to `2409fab7fcdf`, `contract_kappa[transport_model=nemd]` from `7b9e21caad74` to `15229eb22d9e` and `compute_heat_current` from `02678de87aa0` to `bea69e7902f6`. Records 395-399 correct five descriptions, among them the NEMD interface conductance, whose flux is J_region/V_region. No node id changes. The HNEMD parameter `driving_force_magnitude` is in 1/length and `driving_direction` is dimensionless. They were declared as frequencies. The symbol registry gains F_e (1/length), the temperature gradient (temperature/length) and V_region (a volume, not promoted to CellVolume). The dimensional report also binds the per-atom energy E to an energy on the edge that produces HeatCurrent. Bare E stays unregistered because it also names Young's modulus, so the store's contribution gate does not check compute_heat_current. The dimensional report proves `compute_heat_current`, NEMD and HNEMD, and a test proves Green-Kubo from the extensive J and pins NEMD to V_region. The Lean definition `greenKubo` divides by V, and `greenKubo_symm_eq_helfand` gives the Einstein-Helfand estimator (Lambda(m + 1) - Lambda(m - 1))/(4 V kB T^2 dt). The md-correlation binding follows the new Green-Kubo id. CellVolume no longer feeds HeatCurrent, and the map has 312 links (42 parameter). No committed value moves. The graph version moves from `eacbcfe3d3aa` to `765bcce7714b` and the lineage version from `9adbdd1c5753` to `90725755011c`. The re-keyed edge ids take the next minor package version.
- Plot bindings schema 4 adds the parity relation: one field of one node on both axes, the reference on x and the model on y (axis `source`), in one unit on linear axes, with a quoted scalar `metric` pinned to the map like an axis. Every listed operator reads exactly Potential and the axis node, writes the metric node, and its formula's error functional takes exactly two arguments. The axis unit is one a code grounding the node declares, and the metric's unit is the axes' unit and the unit every code that grounds it declares. The energy fit error is refused by its functional, which also takes the atom count, and by its units, and the virial fit error by its dimension. A parity y axis carries `requires: {"structure_set": "sha256"}`, a record fact, and an axis `requires` now takes exactly one of `q_layout` and `structure_set`. The published-file validator refuses `source` outside a parity plot. The resolver gives a parity plot to a run only when the run recorded its metric node, also when the run names its operators, and `plot_bindings_for` lists it under the metric node. No other plot moves for any code. One plot, `mlip.force-parity`: Forces against Forces with the held-out force RMSE of compute_potential_force_fit_error. The README states the renderer's hash rule and its RMSE completeness check at a relative tolerance of 1e-5. No representation writes the reference Forces lineage yet, so the plot draws for no code. GPUMD maps Forces: columns 1-3 of force_train.out or force_test.out, the NEP force, with the structure-set sha256 and the sha256 of nep.txt and nep.in in its conditions, so GPUMD covers 15 nodes. The GPUMD fit-error notes name those hashes as the held-out-set and model hashes and take each RMSE from the rows the code_api names, with loss.out as a five-decimal cross-check. A consumer that reads version 3 must accept `parity`, `source`, `metric` and `requires.structure_set` before it re-vendors. No id moves.
- Plot bindings schema 3 adds the band relation: one node along a q path, one line per branch. The x is the q index as a dimensionless, linear path coordinate: the Cartesian length of the steps between consecutive q points within each segment. It does not advance across a break between segments, and a break is marked. The y names its branch index as `series` and carries `requires: {"q_layout": "path"}`, so a caller drops the plot when that node's record holds a q mesh. Two plots: `phonon.dispersion` (compute_dispersion) and `phonon.linewidth`, the three-phonon HWHM at the q points of a path, on a linear axis. The resolver is unchanged. A consumer that reads version 2 must accept the band relation, `series` and `requires` before it re-vendors. No id moves.
- The paper parser no longer fails on every PDF with pypdf 7. read_pdf set `pypdf.filters.ZLIB_MAX_OUTPUT_LENGTH`, and from pypdf 7.0.0 PdfReader raises DeprecationError when that constant has been changed (6.18.0 to 6.21 only warned). `raise_pdf_limits` now writes `pypdf.Configuration` on pypdf 6.18.0 and later: zlib output 300 MB per stream, decoding work 400 MB, and the content-stream parsing budget 100 M tokens, which a 10 MB vector content stream of dense path data can exceed at the default of 2 M (decoding work from pypdf 6.20.0, the parsing budget from 6.21.0). It never lowers a limit, and a limit of 0 (none) stays 0. pypdf before 6.18.0 still gets the module constant.
- The kaldo three-phonon linewidth reads `Phonons.anharmonic_bandwidth`. It read `Phonons.bandwidth`, which adds the isotopic width when `include_isotopes=True` and is the total channel (kaldo 2.2.1 and 2.3.0, phonons.py). The qe-d3q three-phonon linewidth states that with `isotopic_disorder` or `casimir_scattering` on, the second block of the `lw imag` output, after the frequencies, is the total, and the three-phonon part is lw - lw_iso - lw_cas. The kaldo and qe-d3q code pages follow. No id changes.
- Plot bindings `schema_version` 2. A third relation, `mode`, draws two per-mode fields, one point per q point and branch, joined within one instance. Its operator writes the y node, and the x node is one of its inputs, on every route to one of its inputs, or made together with one. `sum_linewidths` reads no `Frequency`, and every channel it sums reads it. A reduce rule `norm` takes the length of a vector over one cartesian index. Four plots join: `phonon.anharmonic-linewidth-frequency` and `phonon.linewidth-frequency` (the three-phonon and the total half width, on log axes), `phonon.gruneisen` and `phonon.group-velocity` (the norm, in km/s). A consumer that reads version 1 must accept the new relation and rule before it re-vendors. No id changes, and the graph version stays `8491d0b6ad04`.
- Plots found from a run's formula path. `plot_bindings_for_path(nodes, targets=None, operators=None)` takes the map nodes one run recorded, as ids or uids, and returns the bound plots in two roles, primary results and derived physics. A plot belongs to the run when the run recorded its y node, recorded its x node or has x as a source node (a condition such as `Temperature`) or a promoted Structure parameter (such as `CellVolume`), and ran one of the plot's operators. A run that does not state its operators ran an operator when it recorded a node whose every producer the plot lists, or one of the operator's outputs and all of its inputs (the Structure every run has aside) with no other route to that output fed as well. A ground state alone gets no energy-volume plot, and a run that records both TotalEnergy and ElasticConstants gets it only with its operators stated. `phonon.dos` now lists `fourier_to_dos` beside `compute_dos`, so a density of states from either route gets the plot. No code or engine name enters, so every code whose records reach the same nodes gets the same plots. The x axis of a sweep may now be a source node that every route to one of the operator's inputs reads: `contract_kappa[bte_solver=rta]` reads no temperature, which enters through the heat capacity and the BTE. A source node is one no operator derives or that only a `provide_*` operator supplies. Field plots keep the rule that each operator reads or writes both axes. Eleven plots join the four: `electronic.dos`, `phonon.cumulative-kappa-omega`, the harmonic `phonon.heat-capacity-temperature`, `phonon.free-energy-temperature`, `phonon.entropy-temperature` and `phonon.internal-energy-temperature` per mole of primitive cells, `phonon.kappa-temperature` (the full solution of the linearized BTE) and `phonon.kappa-temperature-rta` on log axes, `materials.composite-kappa`, `materials.cure-tg` and `device.vset-barrier`. None has a checked reference yet. `per_ev` and `per_joule` join the unit registry. They were defined and not registered, so an ElectronicDOS spectrum in states per eV failed unit lookup. No id changes, and the graph version stays `8491d0b6ad04`.
- Time gets units: `picosecond` is canonical, the reciprocal of `linear_THz`, and `femtosecond` is 1e-3 ps. `cm2_per_s` (1e-4 m^2/s) joins the diffusivity units, the unit molecular dynamics quotes a self-diffusion coefficient in. A fourth plot binding, `md.msd`, draws the mean squared displacement of `compute_msd` against lag time. The MSD sums three Cartesian components, so the slope of its linear regime is 6 D, the `Diffusivity` of `contract_diffusivity`. It has no checked reference yet. Units do not enter node identity. No id changes, and the graph version stays `8491d0b6ad04`.
- Plot bindings carry references checked by hand with `python -m omai.paper_parser.figures`: each names the published paper and DOI, the arXiv copy it was checked on with its sha256, the figure, the PDF page and the opening words of the caption. The build checks only the quote's length. The phonon density of states cites Togo and Tanaka, Scripta Mater. 108, 1-5 (2015), Fig. 1 of arXiv:1506.08498v1, "(color online) Phonon band structure and DOS of Al." The energy-volume and cumulative conductivity plots have no checked reference yet. LICENSE-DATA gains a fourth note: a quoted caption stays under its own terms, and CC BY 4.0 does not apply to it. No id changes.
- `omai.paper_parser.figures` finds figure captions in a paper's extracted text by the marker that opens a line (`FIG. 2.`, `Fig. 2 |`, `Figure 2:`, `FIG. S2.`) and checks that a caption of a given figure opens with a quote of 5 to 25 words, with the parser's quote normalization. `python -m omai.paper_parser.figures <pdf> --figure N --quote "..."` prints JSON with the PDF page index and the opening of every candidate caption. Axis labels are not read. No id changes.
- Plots bound to operators. `omai/data/plot_bindings.json`, copied to `docs/data/plot_bindings.json`, binds three plots to map operators: the phonon density of states of `compute_dos`, cumulative conductivity against mean free path of `contract_cumulative_kappa[wrt=mfp]` (the mean of the diagonal) and total energy against cell volume for `compute_bulk_modulus_eos` (one point per instance). `python -m omai.plot_bindings --check` resolves each axis against the live map and its unit registry. The authored seeds pin the reviewed node and operator uids. No identity reads the file. No id changes.
- One published value id moves. Glassbrenner and Slack, Phys. Rev. 134, A1058 (1964), Table I, p. A1062, gives germanium at 300 K as 0.60 W/(cm K), to two digits. The committed measurement said 60.2 W/(m K), a digit the table does not print. It is now 60 W/(m K), so its id moves from `28c68638ec69` to `2d164ea39ae3`. The old share stub under `docs/i/` is pruned and the old id no longer resolves. The silicon measurement of the same table, 1.56 W/(cm K) with 5 % accuracy, keeps its value and its id, and its source note now names the table and page. The two kALDo germanium notes and the specification print 60. `tests/golden/openmaterials-expected.json` keeps the 60.2 its frozen PDF prints as `value_text` and marks the entry `expect_duplicate: false`. `docs/openmaterials.pdf` prints 60.2 until it is next built. No node or operator changes.
- Two published value ids move: the PtSe2 bulk thermal conductivity of Donadio and collaborators (arXiv:2111.13395) moves from `ThermalConductivity` to `ThermalConductivity[bte_solver=direct_inverse]`, cross-plane 2.84 W/(m K) `4eaa9f67e155` to `9f27b394f3dc` and in-plane 39.0 W/(m K) `adab238871da` to `7e1b4e1f333d`. The paper states the solver on p. 23: the linearized BTE was solved by directly inverting the scattering tensor on a 21x21x17 q-point mesh in kALDo. The earlier "solver unstated" reading was wrong. The old share stubs under `docs/i/` are pruned and the old ids no longer resolve. The in-plane value still pairs with the FDTR measurement of 41.4 W/(m K) in `docs/data/agreement.json`, and the paper's tag (`paper:ptse2-2021-donadio` in `docs/data/map_layers.json`) now lists the direct-inversion node among its quantities. The gallery example `docs/examples/ptse2-kappa-bte.json` follows its committed value onto that node, so its id moves from `d80eb7cae9d7` to `873062a644b3`. No node or operator changes, and the graph version stays `8491d0b6ad04`.
- `docs/data/releases/openmaterials-ai.json` registers 0.7.0 (tag v0.7.0, commit 6728ee8), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.7.0. No id changes.
- The openmaterials-ai brief, code page and poster install `openmaterials-ai==0.7.0`. The poster and the social card are re-rendered from the brief and show 137 typed quantities, the count the brief has stated since PR 238. They showed 136. No id changes.
- One published value id moves. The kALDo QHGK conductivity of 31.0 W/(m K) at 300 K in a 5x5x5 replicated clathrate supercell (17,000 atoms) belongs to the Si116Ge20 alloy, not to pristine Si136: Table I of Barbalinardo, Chen, Lundgren and Donadio, J. Appl. Phys. 128, 135104 (2020), lists "Si116 Ge20, QHGK, 31.0", and p. 9 calls it the 136-atom system, the 136-atom cell with 15% Ge. The value's material is now "Si116Ge20 clathrate" with the condition Ge_fraction 15%, as on the paper's BTE value for the same alloy, so its id moves from `2f9b6931b3e3` to `d5c4ceea2d99`. The instance file is renamed to match, the paper record follows it, and the old share stub under `docs/i/` is pruned. The kALDo code page always gave the value to Si116Ge20.
- Eight code licenses carry the version grant of the code's own license text, read on 2026-11-18. GPUMD is LGPL-3.0-or-later: it was relicensed on 2026-10-05 (commit ebe1eeb083), and `docs/data/releases/gpumd.json` registers v5.9.1 (commit 11ba6fb) with that license beside v3.9.5, which is GPL-3.0-or-later. ShengBTE is GPL-3.0-or-later, Quantum ESPRESSO GPL-2.0-or-later, PLUMED and xtb LGPL-3.0-or-later, LAMMPS GPL-2.0-only and the D3Q core GPL-2.0-only. i-PI is GPL-3.0-or-later OR MIT. Its GPL text is version 3, and it was recorded as GPL-2.0-or-later. The others were the deprecated bare ids GPL-3.0, GPL-2.0 and LGPL-3.0, which do not say whether later versions are allowed. Each `license_source` now cites the grant. The code pages, the codes index and the specification's code table follow. `tests/test_code_credits.py` rejects a bare or "+" GNU id, and for a code with a registered release it checks the leading SPDX id against the newest release. No id changes.
- The specification states the counts of the data. The Lean layer declares the dimension of 132 map nodes, not 131, and the code table gives GPUMD 14 quantities, not 13. `tests/test_document_counts.py` recomputes both from `docs/data`. The Lean page says the dimension of every node with dimensional content, not of every node. No id changes.
- The silicon verification section of the specification compares kALDo and phono3py with the four committed values: 11% by the direct solution and 16% by RTA, each code with its own force constants and Gaussian broadening of 0.1 THz. It no longer quotes 0.4% and 4% from a comparison on shared force constants that no committed record reproduces. It cites the broadening sweep of `experiments/silicon_tersoff` (script at commit 2119cf0), which shows the gap depends on the broadening, and it marks the four per-mode residuals that come from an uncommitted run. The experiment README no longer says phono3py imposed the acoustic sum rule, which its script does not ask for. The agreement section says the two codes give values 11% and 16% apart, not that they agree. No id changes.
- The citation block on the home page shows, without JavaScript, the date of the newest map record (2026-11-02) as its access date. It showed 2026-10-04, older than the version it cites. With JavaScript it shows the reader's date, as before. No id changes.
- On the code pages, a source the infographic names in its hero, feature or workflow text links to that source, as the facts and the applications already did. The caption under the infographic no longer says "Every number links to its paper": of the 210 passages of figure prose (headline, claim, hero, features and workflow in the 33 briefs) that hold a digit not preceded by a letter or an underscore, 56 on 21 pages name none of their page's source labels. They include settings and defaults such as "fmax 0.05 eV/A" and "1,000 steps". It says the figure draws on the sources it lists, not on papers, since six pages list no paper. The Lean bridge page links its source files on main, not at commit 27f71197, where four thermal Gruneisen files did not exist yet and returned 404. No id changes.

## 0.7.0

Every consumer pins `openmaterials-ai==0.7.0`. The minor version follows README "Versioning": public names are added (`omai.map_layers`, the MeanPotentialEnergy node and its edge `sample_mean_potential_energy`, the quantity tag `mean_potential_energy`, the GPUMD representation of the node, and the package data `omai/data/projects.json`) and none is removed. No record id is re-keyed and no committed value moves. `omai.map_layers`, like the other site generators, imports from the wheel but reads docs/, index/ and lean/ and runs only from a checkout of this repository. The map moves from graph_version `b5d3f4502be2` to `8491d0b6ad04` by records 378-379, the lineage version from `14695f56891b` to `808a954e386e` and the latest share snapshot from `c56731602651` to `b854d4951869`. The packaged kaldo external-solve request moves from `2ce1369c50c6` to `ba921e7c1086`, and its `lineage_id` is unchanged.

- The map gains MeanPotentialEnergy (thermal_transport, Molecular dynamics tier), the canonical-ensemble mean potential energy per atom of classical MD in eV/atom, and its producing edge sample_mean_potential_energy, U_bar = (1/(N N_s)) sum_m V(R_m) from Potential and Trajectory with N the AtomCount. Records 378-379 are one contribution that supersedes nothing, so no existing node or edge uid moves. The node is `31af780e2dae` and the edge `450186839ad8`. A new quantity tag `mean_potential_energy` keeps it apart from the per-mode harmonic InternalEnergy, the static TotalEnergy and the cluster-expansion ConfigurationalEnergy, which share its ENERGY dimension, and from MolarInternalEnergy, which is per mole. The node carries no label: the ensemble, the temperature and the cell are conditions of a value. The GPUMD representation reads thermo.out column 3. The Physlib crosswalk cites CanonicalEnsemble.meanEnergy as related, so 48 of 137 nodes cite a declaration. The graph version moves from `b5d3f4502be2` to `8491d0b6ad04`, the lineage version from `14695f56891b` to `808a954e386e` and the share snapshot from `c56731602651` to `b854d4951869`. The packaged kaldo request is re-minted (`2ce1369c50c6` to `ba921e7c1086`). No committed value moves.
- `docs/data/releases/openmaterials-ai.json` and the packaged `omai/data/registry.json` register 0.6.1 (tag v0.6.1, commit fdf5d14), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.6.1, from the wheel too. The 0.7.0 wheel's registry predates its own tag, so it reports 0.7.0 unregistered. No id changes.
- `omai.map_layers` writes `docs/data/map_layers.json`, the Lean layer of the map. A formula takes the rung of its bindings: a Lean theorem that cites Physlib (29 formulas), a Lean theorem over Mathlib alone (56), a Lean declaration that identifies it without a theorem (0), or no reviewed Lean theorem (49), over 134 formulas at this release. A theorem may state a property of the formula, such as a sign, a symmetry or a bound, rather than the formula itself, and the binding's statement says which. A quantity takes the weakest rung among its producing formulas, counting a formula only when its binding covers that output, or the rung of a theorem about the quantity itself (Temperature): 25 quantities cite Physlib, 47 rest on Mathlib alone and 65 have no reviewed Lean theorem. Conceptual Physlib correspondences, such as the classical harmonic oscillator frequency for Frequency, are listed as related declarations, not as statements. Each binding lists its Physlib declarations at the pinned revision and its bridge declarations with their source line, all within the three axioms the bridge audit allows, and each tier counts its formulas with a Lean theorem. No id changes.
- `docs/data/map_layers.json` gains `tags`, the named areas of the map. A paper in `index/papers` covers the quantities its values sit on and the formulas in its own `formulas` list, never their closure, and the PtSe2 record (`ptse2-2021-donadio`) lists the 14 formulas of its derivation. A project comes from `omai/data/projects.json` (schema_version 1), new package data that holds no project yet. A formula's tier is the tier of its first output in catalog order, not in id order. `write_map_layers` also writes `docs/badge/stat/lean.svg` (Lean theorems, 85/134 operators), whose label and message `lean_badge` gives. The map at /map/ draws each formula as a mark, switches between the OMAI and Lean layers, and frames a paper or code area. No id changes.
- The openmaterials-ai brief, code page and poster install `openmaterials-ai==0.6.1`. No id changes.

## 0.6.1

Every consumer pins `openmaterials-ai==0.6.1`. A patch release: no id is re-keyed and no public name is added or removed. The map moves from graph_version `5124100905c0` to `b5d3f4502be2` by one `edit_meta` record, which corrects a citation, and the latest share snapshot (`docs/data/v/index.json`) moves from `dbed50d60192` to `c56731602651`. `omai.map_layers` and `omai/data/projects.json`, merged after 0.6.0, are not in this release: a new public name takes the next minor version.

- The Every, Tzou, Hasselman and Raj reference in the `nan_effective_kappa` description is Acta Metall. Mater. 40, 123 (1992), not 38, 3105 (1990). An `edit_meta` record (record 377) corrects it. The map moves from graph_version `5124100905c0` to `b5d3f4502be2` and the lineage version from `3f08dcf2117b` to `14695f56891b`. The packaged kaldo external-solve request is re-minted against the new head (`f1d96253c786` to `2ce1369c50c6`), and its `lineage_id` is unchanged. `omai.render` no longer calls a Kamal-Sourour conversion past vitrification an upper bound: the cure record's source detail says the rate law overestimates the rate there, and `omai/vectors/render.json` follows. No record id moves. The OpenMaterials document states when a filler lowers the composite conductivity (both Kapitza-corrected conductivities below km, every sphere radius below a_c = a_K k/(k - km)) instead of naming a_K as the crossover. The openmaterials-ai brief drops the map version hash, which moved with every record.
- The workflow strip of a code infographic wraps a token wider than its column (`overflow-wrap: anywhere` in `omai.infographic`): the openmaterials-ai poster's step 03 ran into step 04. The openmaterials-ai brief states the current map counts (310 links, 33 codes, 90 values), and README.md and the OpenMaterials document correct 308 links to 310 (268 formula), the count since `solve_bte[bte_solver=direct_inverse]` gained two inputs. No id changes.
- `docs/data/releases/openmaterials-ai.json` and the packaged `omai/data/registry.json` register 0.6.0 (tag v0.6.0, commit e6c4e35), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.6.0, from the wheel too. The 0.6.1 wheel's registry predates its own tag, so it reports 0.6.1 unregistered. No id changes.

## 0.6.0

Every consumer pins `openmaterials-ai==0.6.0`. The minor version follows README "Versioning": fourteen edges are re-keyed, each by an `add_edge` plus a `supersede` record, and two published value ids move (below). Records 308-376 hold them with 41 `edit_meta` records. Public names are added (`omai.snapshots`, `omai.submap`, `omai.infographic`, `omai.glyphs`, `omai.briefs`, `POSTERS` in `omai.code_pages` and `omai.code_cards`, `kaldo_solve_bte_direct_spec`) and none is removed. The site generators among them (`omai.snapshots`, `omai.submap`, `omai.briefs`), like `omai.code_pages` before them, import from the wheel but read docs/ and run only from a checkout of this repository. The map moves from graph_version `02b3fc768e66` to `5124100905c0` and the lineage version from `f5a7cb57594f` to `3f08dcf2117b`. The packaged kaldo external-solve request moves from `1a88760844bd` to `f1d96253c786` (seven input nodes); its `lineage_id` `f64affbf549a` is unchanged.

- The positive semidefiniteness of Chaput's collision matrix, a hypothesis of the linearized-BTE binding until now, is proved with exact energy conservation (issue 221). For an even smearing kernel of the frequency offset, x^T Omega~ x = Sum 2 (Gamma - Gamma^db) x^2 plus a sum of squares over momentum-conserving triples, where the detailed-balance linewidth Gamma^db weights each process by s' s''/s with s = sqrt(n(n + 1)) (`chaputCollision_quadratic`). On shell the Bose identities 1 + n' + n'' = s' s''/s and n' - n'' = s' s''/s make the catalog's three-phonon linewidth equal to Gamma^db (`anharmonicLinewidth_eq_detailedBalance`), so with the nonnegative isotope and boundary channels Omega~ and the conductivity of the catalog chain are positive semidefinite (`chaputCollision_posSemidef_onShell`, `lbteKappa_posSemidef_onShell`). The exact identity, not positivity alone, certifies the kernel constant pi/(N_q hbar^2) and the weight 2 sqrt(n''(n'' + 1)) relative to Gamma. Gaussian smearing can leave Omega~ with a negative eigenvalue (issue 221 gives an example), and the tetrahedron method is not covered. The reference codes agree: phono3py weights the third mode by 1/sinh = 2 sqrt(n(n + 1)) and computes |V_3|^2 only when all three frequencies exceed cutoff_frequency, and kALDo restricts the scattering matrix to its physical modes, which is the zero-frequency decoupling the proof assumes. Coverage stays at 85 of 133 operators. No id changes.
- `solve_bte[bte_solver=direct_inverse]` declares what its collision matrix reads (issue 222). It moves from `dee3e5f2230c` to `3e5e0cdbda53` by an `add_edge` plus a `supersede` record (records 375-376). Chaput's Omega~ in its auxiliary formula needs the three-phonon kernel |V_3|^2 and a smeared energy delta, and the edge declared neither. The re-minted edge adds the inputs ForceConstants[order=3] and Eigenvectors, from which compute_linewidth defines |V_3|^2, and the scheme `broadening_param` (stdev) with the parameter `broadening_sigma`, the smearing it shares with compute_linewidth. A test checks that the direct solve declares every input, the parameter and the broadening scheme of that definition. These are what kaldo's `Conductivity(method='inverse')` and phono3py's `CollisionMatrix` read. A new scheme `isotope_scattering=diagonal` records that isotopes enter Omega~ only through the total linewidth on its diagonal, as in kaldo, phono3py and ShengBTE. The QE D3Q representation overrides it to `full`, because its variational solver also scatters isotopes off the diagonal (Fugallo, Lazzeri, Paulatto and Mauri, PRB 88, 045430 (2013), Eq. 13). Each code's representation of the edge carries its linewidth's broadening convention and units, and `kaldo_solve_bte_direct_spec` builds the kaldo spec for a fixed-width run. The formulas are unchanged and no committed value moves. The graph version moves from `e7e0bfd4f7ca` to `5124100905c0`, the lineage version from `1feeefc2b1d6` to `3f08dcf2117b` and the share snapshot from `7cfa947f3e9f` to `dbed50d60192`. The packaged kaldo request is re-minted (`4143d675438b` to `f1d96253c786`) and lists seven input nodes. The Lean binding linearized-bte-conductivity follows the new uid.
- The direct linearized BTE carries local Lean proofs (OMAILinearizedBTE, binding linearized-bte-conductivity), so the formula coverage moves from 83 to 85 of 133 operators and from 73 to 75 nodes. The catalog's Chaput collision matrix is symmetric for an even smearing kernel and a |V_3|^2 symmetric under exchange of its first two modes on momentum-conserving triples, and so is its weighting M = C^(1/2) Omega~ C^(1/2). Without the in-scattering kernel the linear system is solved exactly by the relaxation-time F = v/(2 Gamma). For a symmetric collision matrix the conductivity of any solution is symmetric, and positive semidefinite whenever Chaput's matrix is, which needs exact energy conservation and enters as a hypothesis (the identity that proves it is issue 221). solve_bte[bte_solver=direct_inverse] and contract_kappa[bte_solver=direct_inverse] are no longer recorded as gaps. The edge's missing |V_3|^2 input is issue 222. No id changes.
- An edge uid hashes its main formula, not its auxiliary formulas, yet a code that claims the operator implements both. tests/test_auxiliary_formula_pins.py pins a digest of the auxiliary formulas of each of the seven edges that carry them (tests/fixtures/auxiliary_formula_pins.json), so an auxiliary edit under an unchanged uid fails until the pin is regenerated and this file names the edge and the change (issue 217). No id changes.
- The phonon scattering channels carry local Lean proofs (OMAIPhononScattering, binding phonon-scattering-channels), so the formula coverage moves from 78 to 83 of 133 operators and from 68 to 73 nodes. The Tamura isotope linewidth is nonnegative and, for normalized eigenvectors, at most (pi/4) omega^2 g_max D(omega) with D the density of states smeared with the isotope kernel. The three-phonon linewidth is nonnegative for a |V_3|^2 symmetric under exchange of the two partner phonons, as the Maradudin-Fein form is, and an even smearing kernel that does not increase with the offset, which covers the catalog's Gaussian. For an arbitrary |V_3|^2 it is nonnegative when the kernel vanishes at signed offsets above omega_q nu, and a compiled example with an even but non-monotone kernel gives a negative linewidth. With the Casimir boundary linewidth |v|/(2L) in Matthiessen's sum the relaxation-time mean free displacement never exceeds the boundary length L, with equality exactly when the other channels vanish. sum_linewidths and solve_bte[bte_solver=rta] are no longer recorded as gaps. No id changes.
- The anharmonic and boundary linewidths follow the canonical convention Gamma = Im Sigma = 1/(2 tau) (issue 210). `compute_linewidth[channel=anharmonic_3ph]` moves from `d621418b9f5a` to `bed23822fc14` (records 369-370): its Brillouin-zone sum was divided by the atoms per cell instead of N_q, and its |V_3|^2 kernel carried no hbar^3, so the prefactor pi/(N hbar^2) was dimensionally open and, completed, gave the rate 1/tau. The corrected prefactor is pi/(2 N_q hbar^2) with |V_3|^2 = hbar^3 |V|^2 / (8 omega omega' omega''), an energy squared that now carries the Bloch phases and conjugations of the decay vertex. In angular units this equals phono3py's imaginary self-energy (Togo, Chaput and Tanaka, PRB 91, 094306 (2015)) and half of ShengBTE's rate 1/tau (Li, Carrete, Katcho and Mingo, Comput. Phys. Commun. 185, 1747 (2014)). `compute_boundary_scattering` moves from `6b7443f91473` to `1326da3355b5` (records 371-372): Gamma = |v|/L was the Casimir rate 1/tau, so the linewidth is |v|/(2L), which phono3py's |v|/(4 pi L) in linear THz equals in angular units. Two node descriptions state the convention by `edit_meta` (records 373-374). `solve_bte[bte_solver=direct_inverse]` keeps its id: its collision-matrix constant becomes pi/(N_q hbar^2), the constant of 2 Gamma, in an auxiliary formula, which is not identity. The ShengBTE, phono3py and kaldo boundary notes now state each code's quantity against the canonical linewidth. The graph version moves from `2933ca50010b` to `e7e0bfd4f7ca`, the lineage version from `ba4214ff67d6` to `1feeefc2b1d6` and the share snapshot from `97bc25ba71ed` to `7cfa947f3e9f`. The packaged kaldo request is re-minted (`236ecc1cf14d` to `4143d675438b`). No committed value changes, because each code's linewidth array was already normalized to the canonical convention.
- Three catalog statements are corrected. `compute_isotope_scattering` moves from `651498262f7d` to `7cf53f521738` by an `add_edge` plus a `supersede` record (records 363-364). The Tamura rate weighted the eigenvector overlap with a mass variance g_i whose atom index the inner overlap sum had already bound, and it summed over the Brillouin zone without 1/N_q, so it grew with the q-mesh. The corrected linewidth is Gamma_iso = (pi/4N_q) omega^2 sum_{q'nu'} delta(omega - omega') sum_b g_b |e_b(q nu)* . e_b(q' nu')|^2 with b the basis atom. Tamura's (pi/2N) prefactor (PRB 27, 858 (1983)) gives the rate 1/tau, and the canonical linewidth is Gamma = Im Sigma = 1/(2 tau), the convention under which the kaldo and ShengBTE isotopic arrays are scaled by 0.5. Four descriptions are corrected by `edit_meta` (records 365-368): the Linewidth[channel=isotope] node states the same linewidth, the QuantumKineticEnergy node and the sample_quantum_kinetic_energy edge give the centroid-virial prefactor as 1/(2P) with P the bead count, not 1/(2N), and the SeebeckCoefficient node names its downstream PowerFactor and ZT nodes instead of calling them deferred. The graph version moves from `d188748b014e` to `2933ca50010b`, the lineage version from `c458656768f1` to `ba4214ff67d6` and the share snapshot from `ac3fe0da9d81` to `97bc25ba71ed`. The packaged kaldo request is re-minted (`611488fd3f6a` to `236ecc1cf14d`).
- The physlib crosswalk (`docs/data/physlib_crosswalk.json`) is regenerated at the Lean bridge's pinned Physlib revision (issue 169, step 1). Entries are graded against the declarations the compiled bindings use: `exact` when the declaration is the node's quantity, `related` when a binding producing the node cites it or a formalization would specialize it. Units, dimensions, tuple projections, vacuum constants and classical ensembles standing in for quantum per-mode quantities no longer count, so the classical MicroHamiltonian free energy, entropy and internal energy leave the per-mode nodes, the pressure grade drops to related, and the electronic conductivity cites the record's sigma as exact. 47 of 136 nodes cite at least one declaration (11 exact, six of them on the thermoelectric record), every source line verified against the checkout, and a new `needs_upstream` section gives each of the other 89 a proposal for the upstream definition, naming the bridge module that formalizes it locally where one exists. `tests/test_physlib_crosswalk.py` checks the match-or-proposal completeness, the absence of em dashes and that the pinned revision is the bridge's. The share snapshot and code pages are re-minted because the snapshot freezes the crosswalk. No id changes.
- Two published value ids move: the PtSe2 bulk thermal conductivity of Donadio and collaborators (arXiv:2111.13395), cross-plane `4207b2ffedd2` to `4eaa9f67e155` and in-plane `457f936b93d9` to `adab238871da`. The `method` string of their lineage is reworded (the solver is unstated, so the value sits on the neutral node), and a value id is the hash of its lineage, so the ids follow. The old share stubs under `docs/i/` are pruned and the old ids no longer resolve. One `edit_meta` (record 362) rewords the total Linewidth: the linearized collision operator is a sum over independent mechanisms, so the channel rates add (Matthiessen's rule at the rate level). Graph version `d188748b014e`, lineage `c458656768f1`, snapshot `670a34927c09`.
- No em dashes remain in the hand-written files: 279 occurrences in 57 files, rewritten sentence by sentence with the meaning kept (a comma for a parenthetical, a colon for an explanation, a new sentence for an independent clause, `to` for ranges). Seven descriptions change by `edit_meta` (records 355-361): the quantities BareDynamicalMatrix, the total Linewidth, CumulativeKappa[wrt=mfp], Trajectory, HeatCurrentACF and VelocityAutocorrelation, and the NEMD `contract_kappa`. Two error messages of the representation layer are reworded with their tested words kept, and the table placeholder of one diagnostic script became `n/a`. Graph version `d5966372ca82`, lineage `9bcff4a03446`, snapshot `40bad5cf2755`. The six tests that ran node through `shutil.which` now go through `tests/node_runner.py`, so `OMAI_NODE` covers them. No id changes.
- Lean items 1 to 4 of issue 188. `dispersion_omega2_nonneg` reaches the contract definition `DispersionRelation` and is cited: a solution with a nonzero eigenvector of a positive semidefinite dynamical matrix has real `omega^2 >= 0`. `hellmann_feynman` and `catalogGroupVelocity_eq_deriv` take the eigen-equation and the normalization on a neighbourhood of the point only; `retention_symmetric_relaxation` assumes the rate equation for `t >= 0` only. `springs_fold_stable` and `springs_fold_three_stable` witness the folded-stability hypothesis of the commensurate-wavevector theorem on every finite ring and on `Z/3Z`. Eight simp or ring evaluations of the elasticity definitions and the one-line `tendsto_kapitzaCorrected` move from the cited declarations to the support sets, and the two binding statements keep the clauses the substantive theorems back. No id changes.
- The three catalog-defect formulas of issue 188 item 7 are corrected. `apply_nac_correction` moves from `37f84c36a536` to `b8fd10813fea` (records 346-347): the non-analytic term is the Gonze-Lee q -> 0 form, the wavevector components contracted with the Born charges and with `eps_inf`, the prefactor `4 pi q_e^2/(V_cell sqrt(M_i M_j))`, and the `(alpha, beta)` block of the atom pair the outer product of the contracted charges; the earlier form multiplied free components so that its q dependence cancelled. Its long-wavelength limit is now transcribed as `nonAnalytic` and bound by the static-dielectric binding, so the formula coverage moves from 77 to 78 of 133 operators. The linearized-BTE collision matrix, an auxiliary definition that is not part of the edge identity, is the symmetric weighting `M = C^(1/2) Omega~ C^(1/2)` of Chaput's symmetric collision matrix (diagonal `2 Gamma`, off-diagonal elements weighted by `2 sqrt(n''(n''+1))` of the third mode with `q + q' + q'' = G` and the three energy channels), whose relaxation-time limit is `F = v/(2 Gamma)` and whose conductivity is positive semidefinite whenever `Omega~` is; the earlier form was not symmetric and had the limit `F = hbar c v/(2 Gamma)`. The descriptions of `solve_bte[bte_solver=direct_inverse]` and of the two cumulative-conductivity operators say that a cumulative sum of signed modal terms is a distribution when the terms are nonnegative, and the BornCharges node names its index convention (`edit_meta`, records 348-354). The graph version moves from `2d7cf79f7e45` to `06b0bf80b839` and the lineage version from `80dba7fc47c8` to `98da97c6d855`; the packaged kaldo request is re-minted (`c5bbe38a4b46` to `742f235765ec`).
- Any selection on the map now has a share link. `omai.snapshots` freezes the data a share page reads into `docs/data/v/<sha256>.json`, written once and never rewritten. A snapshot holds the quantities with their names and symbols, the data flow, the public codes, the Lean and physlib status and the uid succession of the map log. `docs/data/v/index.json` names the latest snapshot. A link `https://openmaterials.ai/m/<snapshot prefix>/<selection>` carries the snapshot and a hex bitset over its quantities, so it renders the same page for as long as the snapshot is served. The map's Share button copies the link for whatever is lit, and shift-click picks quantities one by one. The page is `docs/share/index.html`. The site Worker serves it on `/m/` with per-link meta tags, renders a 1200 x 630 card once per link with resvg, stores the card in KV and answers oEmbed on `/oembed`. Code pages embed and share through the same link. `docs/assets/submap.js` draws the submap in the browser and the Worker, checked against `omai.submap` byte for byte. No id changes.
- Review follow-ups of the physlib coverage stack (issue 188, items 5, 6, 8, 10 and 11). Five descriptions are corrected by `edit_meta` (records 341-345): the Nan effective-medium terms are Nan's, not Bruggeman's; a filler lowers the composite conductivity below the crossover radius `a_c = a_K k/(k - k_m)` (Every, Tzou, Hasselman and Raj 1990), not below `a_K`; no bound is proved for the Nan formula outside its dilute range; the Kamal-Sourour conversion carries no proved bound. The paper's dimensional-gate paragraph is refreshed (133 edges, 59 ok, none violated, 74 skipped), the Physlib-cited results are described as citing declarations rather than anchored in README, the paper, llms.txt and the site pages, and the phonon-structure scan notes that a code's eigenvector basis need not lie on a differentiable path. The thermal-Gruneisen and response contract tests pin their own catalog rows and derive the node and operator totals from the live inventory, as does the tranche registry; the response test still pins the bytes of the map log and the version file. Their fixture compiles honour `OMAI_LEAN_PROBE_TIMEOUT`. The graph version moves from `c917b4073f36` to `2d7cf79f7e45` and the lineage version from `cb4f6b4d2adb` to `80dba7fc47c8`; the packaged kaldo request is re-minted (`b7673153f5d2` to `c5bbe38a4b46`). No id changes.
- `lean/bridge/audit.py` and `lean/bridge/verify_contracts.py` read `OMAI_LEAN_PROBE_TIMEOUT` (seconds, default 120) for their two compiler probes, which can exceed two minutes on a loaded host. The audit itself is unchanged. No id changes.
- Review follow-ups of the thermochemistry, atomistic and transport tranches (issue 192). Nine edges are re-minted, each by an `add_edge` plus a `supersede` record (records 308-325), and fifteen descriptions are corrected by `edit_meta` (records 326-340). `compute_reaction_energy` moves from `2f0b118bbe3e` to `2204ada808d0`: the signed formula-unit coefficient now multiplies the atoms of its formula unit, `sum_i c_i N^fu_i dH_f,i`, so 2 Li + 1/2 O2 -> Li2O gives -6.18 eV, not -2.06 eV. `compute_gruneisen` moves from `997206477b90` to `990caec662f7`: the Maradudin-Fein contraction with eigenvectors, masses, Bloch phases and positions replaces the two-index contraction that left three indices free. `compute_heat_current` moves from `c0093343fed4` to `02678de87aa0`: the per-atom virial term `sum_i sum_b W_iab v_ib` replaces the origin-dependent single-atom term. `fourier_to_dos` moves from `d6b71066f0ce` to `c142a31f3e5f`: the transform is normalized by `6/(pi Cv(0))` to the density of states per atom, three states on omega > 0. `compute_static_dielectric` moves from `ea3c7c5ef213` to `f658f73a7983`: Eigenvectors joins its inputs. `compute_electronic_conductivity` (`9fc03548d4ca` to `9b20bb39ed27`), `compute_seebeck` (`8514fb3e8586` to `f34ee134bfed`), `compute_electronic_thermal_conductivity` (`fe7f863a4325` to `b24757dc6349`) and `compute_carrier_mobility` (`c168368c90fa` to `8de71440c521`) change their method scheme from `bte_ibte` to `bte_mrta`, amset's momentum relaxation time approximation. The description records: the energy above the hull is zero on the whole lower hull; the intercalation voltage form holds for monovalent working ions; the surface and grain-boundary forms state their stoichiometric-slab and two-boundary conditions; MolarEnthalpy covers the equilibrium assemblage; the molecular frequencies are the 3N Hessian eigenvalues with the internal subset reported; the heat-current autocorrelation distinguishes linear from circular correlators; PhononDOS and the velocity autocorrelation state their normalization; the ReactionEnergy and HeatCurrent node descriptions follow their producers, and the ReactionEnergy node says that an rxn-network instance carries its dGf(T) temperature as a condition. The graph version moves from `02b3fc768e66` to `c917b4073f36` and the lineage version from `f5a7cb57594f` to `cb4f6b4d2adb`; the packaged kaldo external-solve request is re-minted (`1a88760844bd` to `b7673153f5d2`). Lean: the cited declaration `commonTangent_of_isLocalMin` becomes `commonTangent_of_isLocalExtr` (a public name in `formula_bindings.json`) and needs only a local extremum (its vanishing derivative), and where the equilibrium envelope follows the two-phase chord its tangent intercepts are the common-tangent intercepts (`chemicalPotentials_equilibriumGibbs_of_twoPhaseChord`); the enthalpy monotonicity needs nonnegative temperatures on the interior only; the hull distance reads only the competing set; the thickness statement is pairwise; the corrected reaction energy is transcribed (`catalogReactionEnergy`) and its reference independence is bound, so the formula coverage moves from 76 to 77 of 133 operators; the Wiedemann-Franz statement drops its unused `Sigma_0 != 0`; the VACF spectrum theorems carry the new normalization (integral 3 on omega > 0); the acoustic sum rules need only the first (second order) or second (third order) derivatives of the potential differentiable at the reference, and the elastic-constant symmetries and Voigt bounds need rotation invariance only on a neighbourhood of the reference cell; the St Venant-Kirchhoff energy of the Green-Lagrange strain is a compiled witness (`svkEnergy_elasticConstants_symmetries`, `svkEnergy_elasticConstants`, `svkEnergy_voigt_pos`) with the isotropic constants `(V0/V)(lam delta_ab delta_cd + mu (delta_ac delta_bd + delta_ad delta_bc))`.
- `docs/data/releases/openmaterials-ai.json` registers 0.5.0 (tag v0.5.0, commit 1aac5df), so `release_check` resolves an `execution.registry` row naming `openmaterials-ai` 0.5.0 against the live registry. The 0.5.0 wheel's bundled registry predates the tag and still reports it unregistered. No id changes.
- `docs/data/releases/openmaterials-ai.json` registers 0.5.1 (tag v0.5.1, commit 032fc32), the republished 0.5.0 code. No id changes.
- Each code page under docs/codes/ opens with an infographic drawn from the code's papers and shows a submap of the code's quantities in place of the embedded full map (PR 195). `omai.briefs` reads and checks the brief behind it (docs/data/briefs/<key>.json), `omai.infographic` and `omai.glyphs` draw it, `omai.submap` draws the submap, and `omai.code_cards` screenshots each poster page to docs/assets/infographics/<key>.png. A loop between two quantities of the last tier column stays inside the submap (PR 213). No id changes.

## 0.5.1

The code of 0.5.0, republished. Every openmaterials-ai release file was removed from PyPI on 2026-10-29, and PyPI never accepts a removed filename again, so 0.5.0 cannot be uploaded a second time. Consumers pin `openmaterials-ai==0.5.1`. Against 0.5.0 only the version string changes: no code, record format, vector or id differs. No earlier version is on PyPI any more. Each keeps its git tag.

## 0.5.0

Every consumer pins `openmaterials-ai==0.5.0`. The minor version follows README "Versioning": public names are removed (`omai.lean_identities`, `omai.lean_units`, twelve `KALDO_*` specs, four names of `omai.physlean_export`, one `omai.thermal_transport.representation` module and one `CODE_CREDITS` key) and added (the external-solve snapshot API, `omai.formula_bindings`, `omai.physlib_dimensions`, the code-page generators), and the `ngspice` representation is added. The map moves from graph_version `baf99346621b` to `02b3fc768e66` and the lineage version from `61a981c02604` to `f5a7cb57594f` through append-only contributions: no node, edge or evidence uid is re-keyed. The packaged kaldo external-solve request is re-minted, so its `request_id` moves from `9c65fd692c45` to `1a88760844bd` (three steps, below); its `lineage_id` is unchanged.

- `omai.external_solve` receives a request as an immutable snapshot: `snapshot_request` checks shape and hashes without a map and returns an `ExternalSolveRequestSnapshot`, `validate_request_snapshot` authorizes it against the current store on every call, and `validate_request` accepts either form. Builders detach caller-owned lineage and execution values. Envelope version 1, request and lineage hashing and the executor's `ExternalSolveRequired` behavior are unchanged. docs/external-solve-snapshots.md describes the handoff. No id changes.
- `record_to_fragment` and `envelope_to_fragment` write gzip with a fixed header (MTIME 0, OS byte 255), so with a given zlib a record or envelope encodes to the same fragment on every clock and supported Python. The deflate body still depends on the zlib build (zlib-ng can differ). No id hashes a fragment, and fragments minted before decode as before. No id changes.
- `omai.code_pages`, `omai.code_cards` and `omai.refs_export` generate the per-code pages under docs/codes/ from the registry and the map. No id changes.
- The `kaldo` representation stops listing six interfaces absent from the kaldo 2.2.1 wheel (issue 180): Born charges on `atoms.info`, the Wigner conductivity with its populations and coherences split, and the two cumulative conductivities (against frequency and mean free path). `BornCharges`, `ThermalConductivity[transport_model=wigner]`, `ThermalConductivity[transport_model=wigner_populations]`, `ThermalConductivity[transport_model=wigner_coherences]`, `CumulativeKappa[wrt=omega]` and `CumulativeKappa[wrt=mfp]` keep their uids and lose kaldo coverage. Removed API: `KALDO_BORN_CHARGES`, `KALDO_PROVIDE_BORN_CHARGES`, `KALDO_THERMAL_CONDUCTIVITY_WIGNER`, `KALDO_THERMAL_CONDUCTIVITY_WIGNER_POPULATIONS`, `KALDO_THERMAL_CONDUCTIVITY_WIGNER_COHERENCES`, `KALDO_COMPUTE_KAPPA_WIGNER_POPULATIONS`, `KALDO_COMPUTE_KAPPA_WIGNER_COHERENCES`, `KALDO_COMBINE_KAPPA_WIGNER`, `KALDO_CUMULATIVE_KAPPA_OMEGA`, `KALDO_CUMULATIVE_KAPPA_MFP`, `KALDO_CONTRACT_CUMULATIVE_KAPPA_OMEGA` and `KALDO_CONTRACT_CUMULATIVE_KAPPA_MFP`.
- `omai.physlean_export` keeps `write_export` (without `index_out`) for `docs/data/lean.json`. `build_dimensions_export` moves to `omai.physlib_dimensions`. `build_export`, `DOMAINS` and the `build_graph_dict` re-export are removed (`omai.map_data` still has the last two).
- One private code representation is removed from the public commons: its thermal-transport representation module and re-exports, its credits, release file, `index/codes` entry and `codes.json` and registry key, and its three values on `PhononTransmission` and `ThermalConductance[transport_model=landauer]` with their share pages under `docs/i/`. The representation count moves from 34 to 33 and the value count from 93 to 90. Records 304 to 307 (`edit_meta`) drop the code name from the descriptions of `provide_transmission` and `compute_conductance[transport_model=landauer]` and state their symbols and units; both nodes and both edges stay, and no node or edge uid moves. The graph version moves from `2b27f48fbddb` to `02b3fc768e66`, and the unified lineage version from `45be98afae7c` to `f5a7cb57594f`. The packaged kaldo external-solve request pins the new graph version, so its `request_id` moves from `77ba6b7ef660` to `1a88760844bd`; its `lineage_id` is unchanged. A record whose `execution.registry` names the removed code now gives `{field: "execution.registry", kind: "code"}` as an unlisted code, the same reason as before.
- Removed API: one `omai.thermal_transport.representation` module, its `__all__` names and one `CODE_CREDITS` key. A record whose `execution.registry` names the removed code now also appears in `validate_light(...)["unresolved_registry_rows"]` (reason "not a representation"); under 0.4.0 that row resolved.
- One Lean package. The Lean 4.31 package in `lean/` (pinned to Physlib
  a74414af) is removed, with its generators `omai.lean_identities` and
  `omai.lean_units` and the `lean.yml` workflow. It held five-base node
  dimensions, 13 edge-dimension equalities and 18 theorems that restated
  closed-form formulas (from `Y = N/D` conclude `Y*D = N`), none of which
  certified anything about the physics. `lean/bridge` is the only package.
  Its generated `OMAIPhyslibDimensions.lean` keeps every dimension
  definition and drops the 133 `_exponents` theorems that restated them.
- `docs/data/lean.json` now lists each node's Physlib seven-base ISQ
  declarations from `lean/bridge` (`nodes[id].lean` and `nodes[id].fields`)
  with `physlib_rev` and `lean_toolchain`; the `edges` and `identities` keys
  are gone. 131 nodes have an entry, up from 102.
- `docs/data/lean_roadmap.json` rates formulas as `definition`, `hard` or
  `na`; `easy` and `trivial` merge into `definition`. `proven` now means a
  compiled formula bridge proves a statement about the operator. The Bose-
  Einstein occupation, Dirac delta and Heaviside step count as special
  functions, not code outputs. No id changes.
- `formula_bindings.json` gains the relation `local`: a compiled theorem
  about an OMAI formula that Physlib has no model for. A local binding
  cites no Physlib source, must be compiled and must state conditions and
  remaining obligations. Inventory rows covered only by local bindings have
  status `local` and keep their Physlib gap reason. `operators_compiled` and
  `nodes_compiled` keep their meaning (Physlib-anchored subjects only); new
  counters `operators_compiled_local`, `nodes_compiled_local`,
  `operators_proved`, `nodes_proved`, `operators_local` and `nodes_local`
  report the rest. Payloads without local bindings validate as before; a
  payload with local bindings must carry the new counters. A cited
  declaration may live in any bridge module the evidence source imports.
- New compiled bindings: the quasiharmonic producers (Gibbs energy, C_P, expansion, isothermal modulus, Gruneisen contraction), crystal lattice dynamics (dynamical matrix, dispersion, group velocity) and the relaxation-time conductivity, anchored to Physlib; local bindings for the elastic moduli, composite conductivity and depolarization factor, cure kinetics, the participation ratio, analog-device metrology, Arrhenius transport, the stability energy differences (hull distance, adsorption, intercalation voltage, surface and grain-boundary energies) and the CALPHAD equilibrium outputs (equilibrium Gibbs energy, enthalpy, entropy, chemical potentials, phase fractions, the unary or congruent transition temperature), and the derivatives of an atomistic or cell energy (Hellmann-Feynman force balance, force-constant sum rules and symmetry, central-difference error, cell-stress balance, hyperelastic elastic-constant symmetries and Voigt positivity, molecular normal modes at a minimum). The non-analytic correction, the linearized-BTE collision matrix, the cumulative conductivity of a linearized-BTE solution, the reaction energy (formula-unit coefficients applied to per-atom formation energies) and the mode Gruneisen formula (third-order force constants contracted over two indices with three left free) are recorded as catalog defects in their gap reasons. No id changes.
- Transport bindings: Physlib-anchored bindings for the Boltzmann electronic coefficients (conductivity, Seebeck coefficient and electronic thermal conductivity as Onsager moments of a nonnegative transport window; nonnegative kappa_e, a Physlib thermoelectric material, the Mahan-Sofo bound, the Sommerfeld Lorenz number) and for the phonon density of states and the Landauer conductance (sum rules on a Physlib crystal, the Physlib oscillator heat capacity as the Landauer weight, the conductance quantum); local bindings for the carrier mobility and the electronic density of states, the static dielectric tensor, the molecular-dynamics correlation estimators (velocity autocorrelation, mean squared displacement, heat-current autocorrelation, Green-Kubo conductivity) and the VACF spectrum. The molecular-dynamics heat-current formula is recorded as a catalog defect. No id changes.
- `docs/data/releases/openmaterials-ai.json` registers 0.4.0 (tag v0.4.0), so
  `release_check` resolves an `execution.registry` row naming
  `openmaterials-ai` 0.4.0 against the live registry. The 0.4.0 wheel's
  bundled registry predates the tag and still reports it unregistered. No id
  changes.
- The `ngspice` representation (the ngspice circuit simulator) maps
  `ConductanceState` and `DotProductError`, and
  `docs/data/releases/ngspice.json` registers ngspice-47 (version `47`), so
  a registry row naming `ngspice` 47 resolves. The representation count moves
  from 33 to 34. No node, edge or id changes.
- The map gains PotentialEnergyFitError, PotentialForceFitError and
  PotentialVirialFitError (dft_ground_state) and
  PotentialUncertaintyExceedance[method=committee_force_spread]
  (thermal_transport), each with one producing edge: records 290-295 and
  296-297, two contributions that supersede nothing, so no node or edge uid
  moves. The graph version moves from `baf99346621b` to `9476086d423e` and
  `lineage_version` from `61a981c02604` to `6f66f9c5e9c2`;
  `format_rules_version` stays `227566bf55a0`. The packaged external-solve
  request `omai/tools/kaldo-direct-bte-si.json` pins the new graph version,
  so its `request_id` moves from `9c65fd692c45` to `dd544ee37fd8`. A request
  minted against graph `baf99346621b` fails as a stale map version.
- The analog-device-metrology domain adds `ConductanceRelaxationTime`,
  `InterfaceTrapRelaxationTime` and benchmark-qualified
  `ClassificationAccuracy`. `subthreshold_conductance_tangent_time` evaluates
  the initial raw-conductance tangent under a single-mode subthreshold model.
  `evaluate_reservoir_classification` is an external response-family contract,
  not an executable classifier. Records 298-302 add the three nodes and two
  edges, and record 303 clarifies the `ClassificationAccuracy` description.
  No literature values or code coverage are added. Existing node, edge and
  evidence ids, record-format rules and private-evidence handling are
  unchanged. The graph version moves from `9476086d423e` to `2b27f48fbddb`,
  and the unified lineage version from `6f66f9c5e9c2` to `45be98afae7c`. The
  packaged kaldo external-solve fixture is re-minted against that graph,
  moving its `request_id` from `dd544ee37fd8` to `77ba6b7ef660`. Its
  scientific lineage and `lineage_id` are unchanged. Requests pinned to the
  former graph fail the existing stale-version gate.

## 0.4.0

Every consumer pins `openmaterials-ai==0.4.0`. No id changes: the map, its
operators and graph_version (baf99346) are unchanged.

- Release entries stay append-only: an entry's `license_source` text may
  now be corrected, while `version`, `tag`, `commit`, `released` and `spdx`
  never change.
- `omai.cure_kinetics.evaluate`: `cure_conversion` evaluates
  kamal_cure_conversion as its own integral (Gauss-Legendre in
  s = ln(alpha / (1 - alpha)) and a Newton root, no time step; other rate laws
  refused) and `glass_transition_temperature` evaluates
  dibenedetto_glass_transition. They are registered as the representation
  `openmaterials-ai` on CureConversion and GlassTransitionTemperature (33
  representations). `omai.render.canonical_params` returns the bytes whose
  sha256 a record's `kinetics_params_sha256` and `tg_params_sha256` carry,
  and drops keys whose value is None. A record whose `execution.registry` row
  names `openmaterials-ai` now resolves to a representation: `private_reasons`
  gives `[]` for it (a code reason before) and `release_check` reports
  "version not registered" (before: "not a representation") until a release
  entry lists that version. A new public name and a representation take the
  minor version.
- `omai.composites.evaluate`: `nan_kappa_random` and `nan_kappa_aligned`
  (the aligned node's declared value, al33) evaluate the Nan edges at a
  composite record's conditions (`NAN_KEYS`), with the interface as a
  per-direction series film (the 2004 form). The Kapitza radius is km / G,
  derived; a `kapitza_radius_nm` that disagrees with it is refused.
  `aligned_tensor_components` also returns al11, which is not a node value.
  The representation `openmaterials-ai` now also covers the two Nan nodes
  (still 33 representations).

## 0.3.1

Every consumer pins `openmaterials-ai==0.3.1`.

- One code is marked private: its release file carries `"visibility":
  "private"`, since its source has no public repository, and `registry.json`
  (shipped as `omai/data/registry.json`) and `docs/data/codes.json` carry
  the same key. A record whose `execution.registry` names it gives
  `{field: "execution.registry", kind: "code"}`: such a record with no other
  private evidence, public under 0.3.0, is now private. The site reads
  the live registry; a consumer with a bundled 0.3.0 registry disagrees with
  it until it takes 0.3.1. No id changes.
- `render_interface_conductance` documents `lead_length_nm` as side A's length
  (the first material of `interface_name`); values and ids are unchanged.

## 0.3.0

Every consumer pins `openmaterials-ai==0.3.0`. A consumer that runs the
private-evidence predicate (`omai.evidence.private_reasons`, or the
`private-members.js` it vendors) gives it a registry with the `code` and
`model_labels` tables: the `registry.json` this release ships and publishes
has both, a 0.2.0 copy has neither, so a bundled registry is updated with the
predicate. A record made against a private overlay carries `lineage_version`
and `overlay_version`: `record_light` and `record_simulation` fill them from
the overlay in `roots`, and the validators refuse such a record without them.

0.2.0 deferred overlays, retraction and the composite and cure renderers to
0.2.1. A new renderer or schema field takes the minor version (README.md,
"Versioning"), so they ship as 0.3.0.

### Breaking

- `omai.evidence.private_reasons` raises ValueError, and `private-members.js`
  throws, on a registry without the `code` and `model_labels` tables.
- Both predicates check the code that ran: an `execution.registry` row whose
  `id` is no representation or alias in the registry's `code` table, or whose
  code row has a `visibility` other than `"public"`, gives
  `{field: "execution.registry", kind: "code"}`, and a non-list
  `execution.registry` gives one. A record 0.2.0 reported as public can now
  report private. The release is never checked, and a row whose `version` is
  a key of `model_labels` names a model and gives no code reason.
- The packaged external-solve request `omai/tools/kaldo-direct-bte-si.json`
  pins the new graph version, so its `request_id` moves from `f54665faafd9`
  to `9c65fd692c45`. A request minted against graph `5a967e980890` fails as a
  stale map version.
- `lineage_version` (`version` in docs/data/version.json) moves from
  `9d1d27635859` to `61a981c02604`, and the graph version from
  `5a967e980890` to `baf99346621b`; `format_rules_version` stays
  `227566bf55a0`.

### Re-keyed ids

None. Every id in `omai/vectors/*.json` (lineage, record, render, model,
configuration, release and private-evidence cases), every committed instance
id and every configuration and model uid is unchanged from 0.2.0. The map log
gains records 274-289 (six `add_node` and `add_edge`, ten `edit_meta`) and
supersedes nothing, so no node or edge uid moves. Only the packaged request's
`request_id` moves, with the graph version (see Breaking).

### Added

- Private overlays (`omai.overlays`): a directory laid out like `docs/data/`
  plus `overlay.json` (`{namespace, base_graph_version}`), `map.json` (an
  add-only contribution of `add_node` and `add_edge`) and `registry.json` (the
  vocabulary it adds). `omai.overlays.load(roots)` checks each overlay listed
  in `roots` after the public root and raises `OverlayError` on public uids,
  public node names held for another uid, vocabulary collisions, a reused
  namespace, unnamespaced names, uncredited codes, covered nodes the map does
  not hold, symlinks, and one (code, version) naming two commits.
  `overlay_version(root)` is the sha256 over the base and every non-hidden
  file but `overlay.json`, computed, never stored. The lineage validators and
  writers, `release_check` (new `roots` parameter) and `unregistered_for`
  load the overlays in their `roots`; `ns:Name` nodes resolve, and a record is
  made against one overlay at most. Overlay code releases live at
  `releases/<ns>/<code>.json`. A published node keeps its overlay name in
  `Space.names` and in an optional `names` list on its graph.json node.
  GOVERNANCE.md states the overlay rules. Vector: `overlay.json`, a synthetic
  overlay's files and its `overlay_version`.
- `omai.gates.VOCABULARY` and a `vocabulary` parameter on
  `validate_contribution` (default the public tables).
- Retraction: a model or configuration record may carry
  `retracted: {date, reason}` (a real `YYYY-MM-DD` date, a non-blank reason).
  A retracted uid still resolves, so no record citing it breaks, and it is
  never served as current. `registry.json` lists retracted uids and aliases
  under `retracted` (`{kind: {uid: {date, reason}}}`, present only when a
  record is retracted; none is). `validate_light` reports citations of
  retracted uids under `retracted_citations` (`[{field, uid, reason}]`) and
  never refuses them. `record_configuration` refuses new provenance for a
  retracted cell, and the duplicate matcher skips it. `configurations.json`
  carries the field.
- Renderers in `omai.render`: `render_composite_kappa`,
  `render_interface_conductance` (keyword `potential` required),
  `render_cure_conversion` and `render_glass_transition`. Each requires every
  input its conditions hold and raises KeyError when one is missing or the
  method has no map node (aemd and neg_gk for the interface; any rate law but
  Kamal-Sourour for `CureConversion`); the cure renderers raise ValueError for
  a conversion outside [0, 1]. Each coerces its own number types, so an id
  never depends on how a producer typed 1200 or 1200.0, drops a zero spread,
  writes 4 significant figures in the detail, and cites rate-law and
  DiBenedetto parameters by sha256, never by value. `render.json` gains five
  vectors (15).
- Map: `InterfaceConductance[transport_model=nemd]` (Molecular dynamics tier,
  W/(m^2 K)) with its two-reservoir NEMD edge and a gpumd representation row;
  the Cure kinetics tier with `CureConversion` and
  `GlassTransitionTemperature`, produced by the Kamal-Sourour edge and the
  DiBenedetto edge in the Pascault-Williams form.
- Code visibility: a release file may carry
  `"visibility": "public" | "private"` (absent: public); `check_releases`
  refuses any other value. Every committed release file is public.
- `registry.json` gains `model_labels`, `{release_label: uid}` from the model
  records (`nep89_20250409`); the `model` table is unchanged.
- The wheel ships `omai/data/private-members.js`,
  `docs/assets/private-members.js` byte for byte, read with
  `importlib.resources.files("omai")`.
- `omai/vectors/private.json`: ten code cases (42 in all) and two refused
  registries (`code_missing`, `model_labels_missing`); its fixture registry
  gains `code` and `model_labels`.

### Changed

- The map: 129 nodes, 127 operators, 18 tiers, store head `baf99346621b`
  (289 records). Ten node and edge descriptions move to plain terms as
  `edit_meta` records.
- Wording: plain terms in docstrings, comments, test names and the document;
  no behavior changes.
- `omai.evidence.code_releases(roots)` appends each root's aliases and
  releases in root order (0.2.0 kept the first root holding a
  representation), so an overlay may add a release of a public code. Hidden
  files (a path component starting with ".") are not records or releases.
- README.md: number types in lineage identity (1200 and 1200.0 are
  different lineages). docs/openmaterials.tex describes what ships and states
  this map version.

## 0.2.0

Every consumer that validates records pins `openmaterials-ai==0.2.0` before
any producer emits the new record fields: a 0.1.3 `validate_light` accepts a
0.2.0 record carrying `unregistered` and ignores it (only the 0.1.3 schema
refuses it).

### Breaking

- The closed record schema gains three top-level fields, all outside identity:
  `unregistered` (`[{kind, uid}]`, `kind` `configuration` or `model`, `uid`
  the bare uid), `lineage_version` and `overlay_version` (64 lowercase hex).
  They join `FORMAT_DESCRIPTOR.record_fields`. A 0.1.3 validator
  (`omai.schema.validate_record`) refuses a record carrying any of them. A
  record carrying them has the id of the same lineage without them.
- A cited uid that no registry holds must be listed in `unregistered`;
  `validate_light`, `record_light` and `record_simulation` refuse an unlisted
  one. The citations checked are the configuration pin
  (`material.configuration`, compared without a `sha256:` prefix) and the
  model citation keys `conditions.potential_sha256`,
  `conditions.base_potential_sha256` and `conditions.calibration_sha256`
  (bound under `SetVoltage`, checked wherever it appears). The calibration key
  is fixed by ruling: that calibration is never registered, so a record citing
  it always lists it. A listed uid that later resolves is checked as registered,
  never an error. 0.1.3 refused a configuration pin with no committed record
  and did not check model citations.
- A model citation is the bare uid, 64 lowercase hex, no `sha256:` prefix;
  any other value (a prefix, uppercase, null, "unknown") is refused by the
  lineage validators and by the schema, which now declares the three citation
  keys in `lineage.conditions` (the map stays open otherwise).
- Every 64-hex field refuses a trailing newline: the Python validators use a
  full match, and each 64-hex pattern in the schema ends `(?!\n)$`, since
  Python's `$` matches before a final newline. 0.1.3's Python validators and
  schema accepted `<hex>\n`, which an ECMAScript schema validator refuses.
- `omai.render.render_kappa` raises TypeError when kappa is None (0.1.x
  printed "None"), and its detail text no longer reproduces the bytes 0.1.x
  served (see Changed).
- The packaged external-solve request `omai/tools/kaldo-direct-bte-si.json`
  pins the new graph version, so its `request_id` moves from `1b97039653fe`
  to `f54665faafd9`. A request minted against graph `9802d9e854c9` fails as a
  stale map version.
- `omai/vectors/records.json` goes from 34 to 35 vectors. The new
  `omai:safe_light_with_unregistered_and_versions` carries the three new
  fields and has the id of `mcg:safe_light`; a 0.1.3 schema refuses it.
- `format_rules_version` moves from `1c56768ac39a` to `227566bf55a0`, and
  `lineage_version` (`version` in docs/data/version.json) from `f69b18c18fb7`
  to `9d1d27635859`; the graph version moves from `9802d9e854c9` to
  `5a967e980890`.

### Re-keyed ids

No lineage id and no vector id changes. These map and record ids changed since
0.1.3:

| id | 0.1.3 | 0.2.0 | former id |
|---|---|---|---|
| configuration Si, diamond primitive cell (mp-149) | `55bf22ca8186` | `7b5e77b1062f` | kept under `canonical.aliases` |
| node `PhononDOS` | `9b0af04f9828` | `e14b6cdd007c` | kept as a node alias |
| node `PhaseSpace3Phonon` | `41a47eada8fe` | `ec483cecbdbf` | kept as a node alias |
| edge `compute_dos` | `5030641f5cd4` | `c42288d9daf6` | no alias |
| edge `fourier_to_dos` | `325b66602b58` | `d6b71066f0ce` | no alias |
| edge `compute_phase_space_3phonon` | `d045e62468c7` | `cff24024635e` | no alias |

- The configuration moved because `canonical_uid` now writes signed zero as
  `0.0`. A lattice residue near 1e-16 had a machine-dependent sign, so the
  committed cell hashed to `55bf22ca` where it was minted and to `7b5e77b1`
  on Linux x86-64. `omai.evidence.resolve`, the lineage validators and
  `omai.configurations.load` accept the former uid, so lineages pinning it
  keep their ids. A configuration uid minted elsewhere moves the same way
  when its canonical JSON held a `-0.0`; Si is the only configuration the
  commons holds.
- `PhononDOS` (from frequency) and `PhaseSpace3Phonon` (from dimensionless)
  now have dimension 1/frequency, the dimension of their delta sums;
  dimension is part of node identity. A `lineage.node_uid` pin of the former
  uid still validates. The three edges hash their endpoint uids, so they
  re-minted with their output nodes; their formulas are unchanged. The map log
  records each change as a `supersede`.

### Added

- The evidence registry: `omai/data/registry.json` in the wheel, published as
  `docs/data/registry.json`, with the tables `citation_keys`, `configuration`
  and `model` (each uid and alias mapped to its record) and `code` (every
  representation's aliases and releases). `omai.evidence.resolve(kind, uid,
  roots=None)` reads it.
- Model records (kind `model`, docs/data/models/), uid by
  `omai.evidence.model_uid`: the sha256 of the one evaluated file, or of the
  sorted digest manifest of several. Registered: NEP89 (`nep89_20250409`,
  `75168ece02e8`) and Si.tersoff (`52a93e905968`), each with licence
  `NOASSERTION` and the source searched. `omai.evidence.model_citations`
  reports what a lineage cites.
- Authored code releases (docs/data/releases/<representation>.json,
  `{aliases, releases}`): gpumd 3.9.5, kaldo 2.2.1, lammps 2025.7.22.4.0 and
  2025.7.22.5.0, phono3py 4.4.0, qe qe-7.5 (alias
  `quantum-espresso`), qe-d3q q-e-7.5. `omai.evidence.code_releases` reads
  them. The release check, `omai.lineages.release_check(execution,
  codes=None)`, reports the `execution.registry` rows that resolve to no
  registered release; `validate_light` returns them as
  `unresolved_registry_rows`. Nothing refuses them.
- `omai.evidence.private_reasons(record, registry=None)`: why a record cites
  evidence that is not public, `[{field, kind}]`. `docs/assets/private-members.js`
  is the same predicate for the site; `omai/vectors/private.json` holds the
  cases both agree on.
- `omai.lineages.unregistered_for(lineage, roots=None)`: the `unregistered`
  list a producer declares.
- `roots` on `validate_light`, `record_light` and `record_simulation`: where
  cited uids resolve, by default `docs/data/` in a source tree and the
  registry the wheel ships in an installed package. The two writers also take
  `unregistered`, `lineage_version` and `overlay_version`.
- Installed wheel: configuration pins resolve through the registry the wheel
  ships. 0.1.3 looked for docs/data/configurations/, which an installed
  package lacks, and refused every configuration pin, the committed Si uid
  included. CI builds the wheel, installs it outside the checkout and runs
  tests/installed_wheel.py.
- Vectors: `configurations.json` (the Si structure, its canonical JSON and
  uid; Python only, since it needs spglib), `models.json` (one-file,
  two-file and `training_state` fixtures), `releases.json` (release-check
  cases), `private.json` (private-evidence cases).
- The analog device metrology domain (`omai.analog_device_metrology`), with
  the nodes `ConductanceState`, `ConductanceWindow`,
  `ConductanceDriftExponent`, `StateCoefficientOfVariation`,
  `DotProductError`, `SchottkyBarrierHeight[band_carrier=electron]`,
  `WorkFunction`, `ElectronAffinity`, `ProgrammingPulseEnergy`, `SetVoltage`
  and `RetentionTime`, and ten edges. `MigrationBarrier` joins the materials
  domain.
- Representations: qe-d3q (D3Q and thermal2) and an ev.x `BulkModulus` row
  on qe.
- `canonical_uid` canonicalizes a partially occupied cell, naming such a site
  by its species and occupancies to 5 decimals (0.1.3 raised on it).

### Changed

- `omai.render`: the source detail names the "graph version" (`graph_version`
  in version.json, still passed as `map_version`); kappa and its error are
  written to 4 significant figures in plain decimal, ties rounded half up; a
  run without a spread writes no "+/-" term where 0.1.x printed "+/- None".
  Only the detail text changes: `value`, `uncertainty` and every id stay.
  `render.json` follows the new text and gains two vectors (10).
- `config_dir` on the validators and writers is deprecated, without a
  warning; pass `roots`. It now adds a directory of configuration records to
  the roots, where 0.1.3 replaced the lookup directory with it.
- `omai.badge.map_stats()["operators"]` counts the rows of
  docs/data/lean_roadmap.json, the home page count, instead of the distinct
  edge operators in graph.json.
- Package metadata: `License-Expression: Apache-2.0 AND CC-BY-4.0`. The code
  and the conformance vectors (omai/vectors/) are Apache-2.0; the registry the
  wheel ships under omai/data/ is map data, CC BY 4.0 (LICENSE-DATA, NOTICE).

### Deferred to 0.2.1

- Private overlays and their GOVERNANCE.md text. 0.2.0 validates
  `overlay_version` but nothing computes it yet.
- Retraction of model and configuration records.
- The composite and cure renderers.
