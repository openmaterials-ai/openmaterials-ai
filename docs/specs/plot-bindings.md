# Plot bindings specification

`omai/data/plot_bindings.json` (served on the site at `docs/data/plot_bindings.json`) names the axes of standard literature plots for map operators. Each axis is a map node or one of its continuous indices, with a registered unit and a scale.

Validate the bindings against the live map with:

```bash
python -m omai.plot_bindings --check
# or via the unified CLI:
omai plots
```

The checker resolves the authored `plot_binding_seeds.json` against the live map. It verifies each unit's dimension against its quantity, the unit of a density against the unit of its axis, and that each operator reads or writes the plotted quantities (with two exceptions: the x axis of a sweep may reach the operator upstream, and the x axis of a mode plot may also be produced alongside one of its inputs). The operator of a mode or band plot must write y. Seeds carry reviewed node and operator uids so a re-minted identity stops the build until the plot is reviewed again. No identity reads `plot_bindings.json`, so adding a plot moves no hash.

## Plot relations

- **Field:** draws one node along one of its continuous indices.
- **Sweep:** draws two scalars across instances (one point per run). The x axis may be a source node (such as `Temperature`) read by every route to one of the operator's inputs.
- **Mode:** draws two per-mode fields, one point per q point and branch.
- **Band:** draws one node along a q path, one line per branch. The x axis is the dimensionless linear path coordinate (Cartesian step length between consecutive q points within each segment, never advancing across marked breaks). The y axis carries `requires: {"q_layout": "path"}`, so a caller drops the plot when the record holds a q mesh.
- **Parity (schema 4):** draws one field of one node on both axes (reference on x with `source: "reference"` and model on y with `source: "model"`) in one unit on linear axes with no reduce, quoting a scalar `metric` pinned by uid and dimension.

## Python lookup APIs

- `plot_bindings_for(id, kind=...)` returns the bound plots for a node or operator (parity plots are also listed under their `metric` node).
- `plot_bindings_for_path(nodes, targets=None, operators=None)` returns the bound plots for one run from the map nodes it recorded (and optional operators), separated into primary results and derived physics, with no code name.

## Sweep curve joining (`sweep_curves`)

`sweep_curves(runs, plot)` in `omai/plot_bindings.py` decides which points share a line. Callers that draw sweeps (such as MaterialsCodeGraph) implement the same rule and test against the same cases.

Each sweep binding names the conditions that set its x in `x.conditions`, a list of distinct condition keys, `[]` for none. Only the x axis of a sweep carries the list, and every sweep carries one. The caller cannot add a key. A Temperature x has exactly `["temperature_K", "T"]`. The lists follow what the live engines state:

| Plot | `x.conditions` |
|---|---|
| every Temperature sweep | `["temperature_K", "T"]` |
| `dft.energy-volume` | `["cell_volume_a3"]` |
| `materials.composite-kappa` | `["f"]` |
| `materials.cure-tg` | `["hold_time_s", "CureConversion"]` |
| `device.vset-barrier` | `[]` |

Each run provides `material`, `code`, `conditions`, and `values`. `code` is the code's name, such as `gpumd`. Its version is a condition when stated (`code_version`), so runs without a version join across versions.

1. y is the run's value of the y node. A run with no finite number there is unplaced. Under a `mean_diagonal` y, a run whose `component` condition is anything other than `mean_diagonal` is unplaced. Under any other y, `component` is an ordinary condition.
2. x is the run's value of the x node when it recorded one. A recorded x that is not a finite number (`null`, `NaN`, string, boolean, or an integer no IEEE-754 double can hold) is unplaced and never falls back to a condition. A recorded `Temperature` at or below `0 K` is unplaced with the reason `"Temperature at or below 0 K"`. A source or `Structure` parameter may instead come from a condition in `x.conditions`. `Temperature` is parsed as `omai.derived.temperature_k` parses it: from `temperature_K`, else `T`, each a JSON number or a string matching `^[ \t]*[-+]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][-+]?[0-9]+)?[ \t]*K[ \t]*$` (finite, `> 0 K`, and if both keys are present they must agree to `1e-6 K`). Any other x is read from the first key of `x.conditions`, in list order, that the run states. A derived x (such as `CureConversion`) is never read from a condition, though its `x.conditions` still leave the join key.
3. The join key is `{"code", "conditions", "material"}` with two kinds of keys dropped from `conditions`: the keys in `x.conditions`, and, under a `mean_diagonal` y, a `component` of `"mean_diagonal"`. Every other condition stays, so a stated seed splits the curve.
4. Two runs share a line when the canonical JSON of their join keys is equal. Canonical JSON sorts object keys by UTF-16 code unit at every depth (matching JavaScript's `Object.keys(o).sort()`), uses compact separators `,` and `:`, preserves non-ASCII characters, and formats numbers as JavaScript's `String(number)` does (`300` equals `300.0`, `[8, 8, 8]` equals `[8.0, 8, 8]`, `true` is not `1`). Runs whose conditions contain `NaN`, infinity, an integer outside double range, or a non-string object key are unplaced.
5. Runs at one x on one line are replicas, for example runs whose seeds are not in their conditions. A seed in the conditions splits the curve, which fails closed. Replicas collapse into one point retaining every y and their mean, drawn with spread and never joined by a line. The mean is a plain sum in run order, left to right, starting from 0.0, divided by the number of replicas. JavaScript adds this way, and so does Python 3.11's `sum()`, but Python 3.12 compensates `sum()` over floats. Ten replicas of 0.1 give 0.09999999999999999, and (1e16, 1.0, -1e16) give 0.0.
6. A line needs at least 2 distinct x values. A single distinct x is drawn as a marker with its replica spread and no line.
7. Curves sort by the canonical JSON of their join key using UTF-16 code-unit order (matching JavaScript `<`), and points sort by x.

A run-length setting changed at one temperature (production steps, correlation steps, number of seeds) splits the line, which fails closed. `sweep_curves` also returns every unplaced run with its reason.

## Parity plots and `mlip.force-parity`

For a parity plot (schema 4), every listed operator reads exactly `Potential` and the axis node, writes the `metric` node, and uses a two-argument error functional. The axis unit must be declared by a code grounding the node, and the metric unit must match the axis unit and every code grounding the metric. (Energy fit error and virial fit error are therefore refused.) The y axis carries `requires: {"structure_set": "sha256"}`; a caller drops the plot unless the y record cites `structure_set_sha256`. `source` and `metric` are refused outside parity plots. The resolver offers a parity plot only when the run recorded its `metric` node.

`mlip.force-parity` draws `Forces` against `Forces` and quotes `PotentialForceFitError`:

- **Model series:** a `Forces` record citing `conditions.structure_set_sha256` and `conditions.potential_sha256`.
- **Reference series:** the labels of the registered dataset record (`kind: "dataset"`, uid equal to the structure-set file sha256) cited by the y record.
- **Pairing gate:** the renderer pairs series only when `Forces.conditions.structure_set_sha256 == PotentialForceFitError.conditions.heldout_set_sha256`, `potential_sha256` values match, `zbl_sha256` values match (or are both absent), and row counts match. For GPUMD it reads columns 1-3 (model) and 4-6 (echoed reference labels) row by row.
- **Leakage guard:** the renderer drops the plot if the held-out set hash equals the model record's `training_set_sha256` or if the model states no training set. (These hashes are producer claims; disjointness beyond identical-file equality is not checked by code, and seeded splits must be materialized as separate files to be cited.)
- **Completeness check:** the renderer recomputes RMSE over every drawn held-out component (all rows, never decimated) and drops the plot if relative error against `rmse_F` exceeds `1e-5`. GPUMD's float32 RMSE and five-decimal `loss.out` are cross-checks, not the canonical value. Training points may be drawn only as a separate labelled series and never enter the held-out RMSE.
