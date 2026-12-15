"""Plot bindings resolve against the live map and stay outside its identities."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

import omai.plot_bindings as plot_bindings_module
from omai.formula_bindings import catalog_inventory
from omai.plot_bindings import (
    build_plot_bindings,
    plot_bindings_for,
    plot_bindings_for_path,
    sweep_curves,
    validate_plot_bindings,
)

_ROOT = Path(__file__).resolve().parents[1]
_SEEDS = json.loads((_ROOT / "omai/data/plot_binding_seeds.json").read_text())


@pytest.fixture(scope="module")
def built() -> dict:
    return build_plot_bindings()


@pytest.fixture(scope="module")
def inventory() -> dict:
    inv = catalog_inventory()
    return {"node": {r["id"]: r["uid"] for r in inv["nodes"]},
            "operator": {r["id"]: r["uid"] for r in inv["operators"]}}


@pytest.mark.parametrize("rel", ["omai/data/plot_bindings.json", "docs/data/plot_bindings.json"])
def test_committed_files_match_the_live_map(built, rel):
    assert json.loads((_ROOT / rel).read_text()) == built


def test_schema_accepts_built_and_rejects_unknown_keys(built):
    validate_plot_bindings(built)
    bad = copy.deepcopy(built)
    bad["plots"][0]["x"]["colour"] = "red"
    with pytest.raises(jsonschema.ValidationError):
        validate_plot_bindings(bad)


@pytest.mark.parametrize("drop", ["dimension", "index_kind"])
def test_published_axes_carry_built_keys(built, drop):
    bad = copy.deepcopy(built)
    next(p for p in bad["plots"] if "index" in p["x"])["x"].pop(drop)
    with pytest.raises(ValueError, match="not a built axis"):
        validate_plot_bindings(bad)


def _seed(inventory: dict, plot_id: str, **edits) -> dict:
    """One seed with edits; a changed node or operator takes its live uid."""
    seeds = copy.deepcopy(_SEEDS)
    plot = next(p for p in seeds["plots"] if p["id"] == plot_id)
    for path, value in edits.items():
        if path == "operators":
            value = [{"id": op, "uid": inventory["operator"].get(op, "0" * 64)} for op in value]
        target = plot
        *head, last = path.split("__")
        for key in head:
            target = target[key]
        if value is None:
            target.pop(last)
        else:
            target[last] = value
        if last == "node":
            target["node_uid"] = inventory["node"].get(value, "0" * 64)
    seeds["plots"] = [plot]
    return seeds


@pytest.mark.parametrize("plot_id, edits, message", [
    ("phonon.dos", {"operators": ["compute_phonon_dos"]}, "is not an operator"),
    ("phonon.dos", {"operators": ["solve_ground_state"]}, "neither reads nor writes PhononDOS"),
    ("phonon.dos", {"x__node": "PhononDensity", "y__node": "PhononDensity"}, "is not a map node"),
    ("phonon.dos", {"y__unit": "linear_THz"}, "not inverse_frequency"),
    ("phonon.dos", {"x__unit": "states/THz"}, "is not registered"),
    ("phonon.dos", {"x__unit": "angular_THz"}, "takes per_angular_THz"),
    ("phonon.dos", {"x__unit": "inverse_cm"}, "takes per_inverse_cm"),
    ("phonon.dos", {"x__reduce": {"rule": "mean_diagonal", "indices": ["alpha", "beta"]}},
     "belongs on the y axis"),
    ("phonon.cumulative-kappa-mfp", {"x__index": "mfp"}, "not a continuous axis"),
    ("phonon.cumulative-kappa-mfp", {"x__index": "omega"}, "carries no index"),
    ("phonon.cumulative-kappa-mfp", {"y__reduce": None}, "one free index"),
    ("phonon.cumulative-kappa-mfp",
     {"y__reduce": {"rule": "mean_diagonal", "indices": ["alpha", "mfp_bin"]}},
     "two cartesian indices"),
    ("dft.energy-volume", {"relation": "field"}, "one free index"),
    ("dft.energy-volume", {"x__unit": "angstrom"}, "is not volume"),
    ("dft.energy-volume", {"operators": ["compute_dos"]}, "neither reads nor writes"),
    ("dft.energy-volume", {"x__node": "Temperature", "x__unit": "kelvin"},
     "neither reads nor writes Temperature"),
    ("dft.energy-volume", {"x__node": "TotalEnergy", "x__unit": "ev"}, "two scalars"),
    ("dft.energy-volume", {"x__field": "bogus"}, "scalar parameter with no fields"),
    ("dft.energy-volume", {"x__reduce": {"rule": "mean_diagonal", "indices": ["alpha", "beta"]}},
     "scalar parameter with no fields"),
    ("md.msd", {"x__unit": "angstrom"}, "not time"),
    ("md.msd", {"x__index": "t"}, "carries no index"),
    ("md.msd", {"y__unit": "angstrom"}, "not length_squared"),
    ("electronic.dos", {"y__unit": "per_joule"}, "takes per_ev"),
    ("phonon.kappa-temperature", {"x__node": "TotalEnergy", "x__unit": "ev"},
     "nor has it upstream as a source"),
    ("phonon.kappa-temperature", {"x__node": "MolarVolume", "x__unit": "m3_per_mol"},
     "nor has it upstream as a source"),
    ("phonon.heat-capacity-temperature", {"operators": ["contract_kappa[bte_solver=rta]"]},
     "neither reads nor writes MolarHeatCapacity"),
    ("device.vset-barrier", {"x__node": "Temperature", "x__field": "temperature",
                             "x__unit": "kelvin", "y__node": "ConductanceWindow",
                             "y__field": "W_G", "y__unit": "dimensionless",
                             "operators": ["contract_conductance_window"]},
     "nor has it upstream as a source"),
    ("phonon.gruneisen", {"x__node": "PhononDOS", "x__field": None, "x__index": "omega",
                          "x__unit": "linear_THz"}, "two per-mode fields"),
    ("phonon.gruneisen", {"x__node": "Gruneisen", "x__field": "gamma_G", "x__unit": "dimensionless"},
     "two per-mode fields"),
    ("phonon.gruneisen", {"y__node": "ThermalConductivity[bte_solver=rta]", "y__field": "kappa",
                          "y__unit": "W_per_m_per_K",
                          "operators": ["contract_kappa[bte_solver=rta]"]}, "two per-mode fields"),
    ("phonon.group-velocity", {"operators": ["contract_kappa[bte_solver=rta]"]},
     "does not write GroupVelocity"),
    ("phonon.group-velocity", {"y__reduce": None}, "two per-mode fields"),
    ("phonon.group-velocity", {"y__reduce": {"rule": "norm", "indices": ["alpha", "q"]}},
     "norm takes one cartesian index"),
    ("phonon.gruneisen", {"x__node": "HeatCapacity", "x__field": "c", "x__unit": "J_per_K"},
     "nor is it on every route"),
    ("phonon.linewidth-frequency", {"operators": ["compute_isotope_scattering"]},
     "does not write Linewidth"),
    ("device.vset-barrier", {"y__node": "RetentionTime", "y__field": "tau_ret",
                              "y__unit": "picosecond"},
     "neither reads nor writes RetentionTime"),
])
def test_seed_errors_name_the_fault(inventory, plot_id, edits, message):
    with pytest.raises(ValueError, match=message):
        build_plot_bindings(_seed(inventory, plot_id, **edits))


@pytest.mark.parametrize("edit", ["node", "operator"])
def test_a_moved_uid_needs_review(inventory, edit):
    seeds = _seed(inventory, "phonon.dos")
    if edit == "node":
        seeds["plots"][0]["y"]["node_uid"] = "0" * 64
    else:
        seeds["plots"][0]["operators"][0]["uid"] = "0" * 64
    with pytest.raises(ValueError, match="re-review required"):
        build_plot_bindings(seeds)


@pytest.mark.parametrize("path, value", [
    ("y__reduce__rule", "sum"), ("relation", "histogram"), ("why", None),
    ("operators", ["compute_dos", "compute_dos"]),
])
def test_schema_guards_the_seeds(inventory, path, value):
    with pytest.raises(jsonschema.ValidationError):
        plot_id = "phonon.cumulative-kappa-mfp" if "reduce" in path else "phonon.dos"
        build_plot_bindings(_seed(inventory, plot_id, **{path: value}))


def test_building_bindings_moves_no_identity():
    probe = """
import hashlib, json
from omai.lineages import format_rules_version
from omai.map_data import DOMAINS, build_graph_dict
def digest():
    return hashlib.sha256(json.dumps([build_graph_dict(DOMAINS), format_rules_version()],
                                     sort_keys=True).encode()).hexdigest()
before = digest()
from omai.plot_bindings import build_plot_bindings
build_plot_bindings()
assert digest() == before
"""
    subprocess.run([sys.executable, "-c", probe], cwd=_ROOT, check=True)


def test_no_identity_code_reads_plot_bindings():
    # cli.py is a top-level user dispatcher, never imported by library/identity code.
    readers = [p.relative_to(_ROOT).as_posix() for p in (_ROOT / "omai").rglob("*.py")
               if p.name not in {"plot_bindings.py", "cli.py"}
               and "plot_bindings" in p.read_text(encoding="utf-8")]
    assert readers == []
    cli_importers = [p.relative_to(_ROOT).as_posix() for p in (_ROOT / "omai").rglob("*.py")
                     if p.name != "cli.py" and "omai.cli" in p.read_text(encoding="utf-8")]
    assert cli_importers == []


def test_lookup_by_node_and_operator():
    assert [p["id"] for p in plot_bindings_for("PhononDOS", kind="node")] == ["phonon.dos"]
    assert [p["id"] for p in plot_bindings_for("compute_dos", kind="edge")] == ["phonon.dos"]
    assert [p["id"] for p in plot_bindings_for("CellVolume")] == ["dft.energy-volume"]
    assert plot_bindings_for("PhononDOS", kind="operator") == []
    assert [p["id"] for p in plot_bindings_for("compute_msd", kind="edge")] == ["md.msd"]
    assert [p["id"] for p in plot_bindings_for("fourier_to_dos", kind="edge")] == ["phonon.dos"]
    rows = plot_bindings_for("TotalEnergy")
    rows[0]["x"]["unit"] = "changed"
    assert plot_bindings_for("TotalEnergy")[0]["x"]["unit"] == "angstrom_cubed"


def test_references_quote_the_caption_opening(inventory, built):
    cited = {p["id"]: [r["copy"] for r in p.get("references", [])] for p in built["plots"]}
    assert cited == {plot_id: [] for plot_id in cited} | {
        "dft.energy-volume": ["arXiv:2305.17274v1"],
        "phonon.anharmonic-linewidth-frequency": ["arXiv:2104.04895v1", "arXiv:2104.04895v1"],
        "phonon.cumulative-kappa-mfp": ["arXiv:1107.5288v1"],
        "phonon.dispersion": ["arXiv:1304.2626v1", "arXiv:1107.5288v1", "arXiv:1501.00691v2"],
        "phonon.dos": ["arXiv:1506.08498v1", "arXiv:1107.5288v1", "arXiv:1501.00691v2"],
        "phonon.kappa-temperature": ["arXiv:1212.0470v2", "arXiv:2104.04895v1"],
        "phonon.kappa-temperature-rta": ["arXiv:1107.5288v1"],
        "phonon.linewidth": ["arXiv:1304.2626v1"]}
    assert len(cited) == 24
    seeds = _seed(inventory, "phonon.dos")
    seeds["plots"][0]["references"][0]["quote"] = "DOS of Al."
    with pytest.raises(ValueError, match="it has 3"):
        build_plot_bindings(seeds)
    seeds["plots"][0]["references"][0]["quote"] = "word " * 26
    with pytest.raises(ValueError, match="it has 26"):
        build_plot_bindings(seeds)
    seeds["plots"][0]["references"][0]["figure"] = "1a"
    with pytest.raises(jsonschema.ValidationError):
        build_plot_bindings(seeds)


def _ids(result: dict) -> dict:
    return {role: [p["id"] for p in plots] for role, plots in result.items()}


def test_path_of_a_relaxation_time_run():
    recorded = ["Frequency", "PhononDOS", "HeatCapacity", "GroupVelocity",
                "Linewidth[channel=total]", "MeanFreeDisplacement[bte_solver=rta]",
                "ThermalConductivity[bte_solver=rta]"]
    assert _ids(plot_bindings_for_path(recorded)) == {
        "primary_result": ["phonon.dos", "phonon.kappa-temperature-rta"],
        "derived_physics": ["phonon.dispersion", "phonon.group-velocity",
                            "phonon.linewidth-frequency"]}
    three_phonon = ["Frequency", "Linewidth[channel=anharmonic_3ph]"]
    assert _ids(plot_bindings_for_path(three_phonon)) == {
        "primary_result": ["phonon.anharmonic-linewidth-frequency", "phonon.linewidth"],
        "derived_physics": ["phonon.dispersion"]}
    by_target = plot_bindings_for_path(recorded, targets="ThermalConductivity[bte_solver=rta]")
    assert _ids(by_target) == {
        "primary_result": ["phonon.kappa-temperature-rta"],
        "derived_physics": ["phonon.group-velocity", "phonon.dispersion",
                            "phonon.linewidth-frequency", "phonon.dos"]}


def test_path_of_an_exact_solution_draws_what_it_recorded():
    recorded = ["Frequency", "HeatCapacity", "MolarHeatCapacity",
                "MeanFreeDisplacement[bte_solver=direct_inverse]",
                "ThermalConductivity[bte_solver=direct_inverse]", "CumulativeKappa[wrt=mfp]"]
    got = _ids(plot_bindings_for_path(recorded, targets=[
        "ThermalConductivity[bte_solver=direct_inverse]"]))
    assert got == {"primary_result": ["phonon.kappa-temperature"],
                   "derived_physics": ["phonon.dispersion", "phonon.cumulative-kappa-mfp",
                                       "phonon.heat-capacity-temperature"]}


def test_path_by_uid_and_the_eos_plot_writes_its_target(inventory):
    uids = [inventory["node"]["TotalEnergy"], inventory["node"]["BulkModulus"]]
    assert _ids(plot_bindings_for_path(uids)) == {"primary_result": ["dft.energy-volume"],
                                                  "derived_physics": []}
    assert _ids(plot_bindings_for_path(["BulkModulus"])) == {"primary_result": [],
                                                             "derived_physics": []}


def test_path_names_no_code_and_returns_copies():
    rows = plot_bindings_for_path(["MeanSquaredDisplacement", "Diffusivity"])
    assert _ids(rows) == {"primary_result": [], "derived_physics": ["md.msd"]}
    rows["derived_physics"][0]["x"]["unit"] = "changed"
    again = plot_bindings_for_path(["MeanSquaredDisplacement", "Diffusivity"])
    assert again["derived_physics"][0]["x"]["unit"] == "picosecond"


_COMPOSITE = ["ThermalConductivity[role=matrix]", "ThermalConductivity[role=filler]",
              "InterfaceConductance", "FillerVolumeFraction",
              "ThermalConductivity[effective_medium=nan,orientation=random]"]


@pytest.mark.parametrize("nodes", [
    ["TotalEnergy"],
    ["TotalEnergy", "ElasticConstants", "BulkModulus"],
    ["ThermalConductivity[effective_medium=nan,orientation=random]"],
    _COMPOSITE,
])
def test_path_needs_an_operator_that_ran(nodes):
    """A ground state, two fed routes to one node and a Hasselman-Johnson result get no plot."""
    assert _ids(plot_bindings_for_path(nodes)) == {"primary_result": [], "derived_physics": []}


@pytest.mark.parametrize("nodes, plot_id", [
    (["PhononDOS"], "phonon.dos"),
    (["Trajectory", "VelocityAutocorrelation", "PhononDOS"], "phonon.dos"),
    (_COMPOSITE + ["DepolarizationFactor"], "materials.composite-kappa"),
    (["SetVoltage"], "device.vset-barrier"),
])
def test_path_finds_the_route_from_the_records(nodes, plot_id):
    assert _ids(plot_bindings_for_path(nodes)) == {"primary_result": [plot_id],
                                                   "derived_physics": []}


def test_stated_operators_tell_routes_apart(inventory):
    recorded = ["TotalEnergy", "BulkModulus"]
    elastic = ["compute_stress_cell", "compute_elastic_constants", "contract_bulk_modulus"]
    assert _ids(plot_bindings_for_path(recorded, operators=elastic)) == {
        "primary_result": [], "derived_physics": []}
    eos = [inventory["operator"]["compute_bulk_modulus_eos"]]
    assert _ids(plot_bindings_for_path(recorded, operators=eos)) == {
        "primary_result": ["dft.energy-volume"], "derived_physics": []}


@pytest.mark.parametrize("nodes, kwargs, message", [
    (["PhononDOS", "phono3py"], {}, "is not a map node"),
    ([], {}, "at least one node"),
    (["PhononDOS"], {"targets": ["ThermalConductivity"]}, "were not recorded"),
    (["PhononDOS"], {"targets": []}, "at least one target"),
    (["PhononDOS"], {"operators": ["phonopy"]}, "is not an operator"),
])
def test_path_errors_name_the_fault(nodes, kwargs, message):
    with pytest.raises(ValueError, match=message):
        plot_bindings_for_path(nodes, **kwargs)


@pytest.mark.parametrize("edits", [
    {"y__node": "Linewidth[channel=anharmonic_3ph]",
     "operators": ["compute_linewidth[channel=anharmonic_3ph]"]},
    {"y__node": "ParticipationRatio", "y__field": "p", "y__unit": "dimensionless",
     "y__scale": "linear", "operators": ["compute_participation_ratio"]},
])
def test_mode_x_may_be_read_on_every_route_or_made_alongside(inventory, edits):
    """A channel's own linewidth reads Frequency. The participation ratio reads the
    eigenvectors that compute_dispersion makes together with the frequencies."""
    built = build_plot_bindings(_seed(inventory, "phonon.linewidth-frequency", **edits))
    assert built["plots"][0]["relation"] == "mode"


def test_band_plots_draw_one_node_along_a_q_path(built):
    by_id = {p["id"]: p for p in built["plots"]}
    for plot_id, node in (("phonon.dispersion", "Frequency"),
                          ("phonon.linewidth", "Linewidth[channel=anharmonic_3ph]")):
        plot = by_id[plot_id]
        assert plot["relation"] == "band"
        assert plot["x"]["node"] == plot["y"]["node"] == node
        assert (plot["x"]["index"], plot["x"]["index_kind"]) == ("q", "qpoint")
        assert plot["x"]["dimension"] == "dimensionless"
        assert plot["y"]["series"] == "nu"
        assert plot["y"]["requires"] == {"q_layout": "path"}
        assert plot["y"]["scale"] == "linear"


@pytest.mark.parametrize("edit, match", [
    (lambda p: p["y"].pop("series"), "one line per branch"),
    (lambda p: p["y"].update(series="q"), "one line per branch"),
    (lambda p: p["y"].update(series="alpha"), "not a free index"),
    (lambda p: p["y"].pop("requires"), "requires a q path"),
    (lambda p: p["x"].update(requires={"q_layout": "path"}), "on the y axis"),
    (lambda p: p.update(relation="field"), "not a continuous axis"),
    (lambda p: p["x"].update(scale="log"), "path coordinate is linear"),
])
def test_band_shape_is_checked(inventory, edit, match):
    seeds = _seed(inventory, "phonon.dispersion")
    edit(seeds["plots"][0])
    with pytest.raises(ValueError, match=match):
        build_plot_bindings(seeds)


@pytest.mark.parametrize("requires", [{"q_layout": "path"}, {"structure_set": "sha256"}])
def test_requires_belongs_to_a_band_or_parity_plot(inventory, requires):
    seeds = _seed(inventory, "phonon.dos")
    seeds["plots"][0]["y"]["requires"] = requires
    with pytest.raises(ValueError, match="requires belongs to a band or parity plot"):
        build_plot_bindings(seeds)


def test_series_belongs_to_a_band_plot(inventory):
    seeds = _seed(inventory, "phonon.dos")
    seeds["plots"][0]["y"]["series"] = "omega"
    with pytest.raises(ValueError, match="series belongs to a band plot"):
        build_plot_bindings(seeds)


def test_band_operator_writes_y(inventory):
    seeds = _seed(inventory, "phonon.linewidth", operators=["compute_dispersion"])
    with pytest.raises(ValueError, match="does not write"):
        build_plot_bindings(seeds)


def test_force_parity_draws_reference_against_model_and_quotes_the_fit_error(built):
    plot = next(p for p in built["plots"] if p["id"] == "mlip.force-parity")
    assert plot["relation"] == "parity"
    assert [op["id"] for op in plot["operators"]] == ["compute_potential_force_fit_error"]
    for axis, source in ((plot["x"], "reference"), (plot["y"], "model")):
        assert (axis["node"], axis["field"], axis["unit"], axis["scale"], axis["source"]) == (
            "Forces", "F", "eV_per_A", "linear", source)
        assert axis["dimension"] == "force"
    assert plot["y"]["requires"] == {"structure_set": "sha256"}
    assert "requires" not in plot["x"]
    metric = plot["metric"]
    assert (metric["node"], metric["field"], metric["unit"], metric["dimension"]) == (
        "PotentialForceFitError", "rmse_F", "eV_per_A", "force")
    assert "scale" not in metric
    for words in ("over all held-out components", "structures from the same dataset",
                  "for many potentials"):
        assert words in plot["why"].lower()


_ENERGY_PARITY = {"x__node": "TotalEnergy", "x__field": "E_tot", "x__unit": "ev",
                  "y__node": "TotalEnergy", "y__field": "E_tot", "y__unit": "ev",
                  "metric__node": "PotentialEnergyFitError", "metric__field": "rmse_E",
                  "operators": ["compute_potential_energy_fit_error"]}
_VIRIAL_PARITY = {"x__node": "Stress", "x__field": "sigma", "x__unit": "GPa",
                  "y__node": "Stress", "y__field": "sigma", "y__unit": "GPa",
                  "metric__node": "PotentialVirialFitError", "metric__field": "rmse_W",
                  "operators": ["compute_potential_virial_fit_error"]}


_PER_ATOM = {"x__unit": "ev_per_atom", "y__unit": "ev_per_atom", "metric__unit": "ev_per_atom"}


@pytest.mark.parametrize("edits, message", [
    (_ENERGY_PARITY | {"metric__unit": "ev_per_atom"},
     "functional of compute_potential_energy_fit_error takes 3 arguments"),
    (_ENERGY_PARITY | {"metric__unit": "ev"},
     "functional of compute_potential_energy_fit_error takes 3 arguments"),
    (_ENERGY_PARITY | _PER_ATOM, "no code that grounds TotalEnergy declares ev_per_atom"),
    (_VIRIAL_PARITY | {"metric__unit": "ev_per_atom"},
     "functional of compute_potential_virial_fit_error takes 4 arguments"),
    (_VIRIAL_PARITY | {"metric__unit": "GPa"}, "is energy_per_length_cubed, not energy"),
    (_VIRIAL_PARITY | {"metric__node": "Pressure", "metric__field": "P", "metric__unit": "GPa",
                       "operators": ["contract_pressure"]},
     "does not read exactly Potential and Stress"),
])
def test_parity_refuses_the_energy_and_virial_fit_errors(inventory, edits, message):
    """rmse_E shares a dimension with TotalEnergy, not a unit, and its functional also takes N.
    rmse_W is an energy per atom and does not share a dimension with Stress, and its functional
    also takes V_cell and N."""
    with pytest.raises(ValueError, match=message):
        build_plot_bindings(_seed(inventory, "mlip.force-parity", **edits))


def test_the_functional_rule_alone_refuses_energy_drawn_per_atom(inventory, monkeypatch):
    """With every unit rule passed, the atom count in the energy functional still refuses it."""
    monkeypatch.setattr(plot_bindings_module, "_declared_units", lambda node, field: {"ev_per_atom"})
    with pytest.raises(ValueError, match="takes 3 arguments"):
        build_plot_bindings(_seed(inventory, "mlip.force-parity", **_ENERGY_PARITY | _PER_ATOM))


@pytest.mark.parametrize("edits, message", [
    ({"y__source": "reference"}, "reference on x and the model on y"),
    ({"x__source": None}, "reference on x and the model on y"),
    ({"x__scale": "log"}, "axes are linear"),
    ({"y__unit": "Ry_per_bohr"}, "in one unit"),
    ({"y__node": "TotalEnergy", "y__field": "E_tot", "y__unit": "ev"}, "one field of one node"),
    ({"y__reduce": {"rule": "norm", "indices": ["alpha"]}}, "with no reduce"),
    ({"metric": None}, "quotes a metric"),
    ({"metric__field": "rmse"}, "name one field"),
    ({"metric__unit": "ev"}, "is energy, not force"),
    ({"metric__unit": "N"}, "is not registered"),
    ({"metric__node": "Forces", "metric__field": "F"}, "not one scalar"),
    ({"metric__node": "ForceSet"}, "is not a map node"),
    ({"x__unit": "Ry_per_bohr", "y__unit": "Ry_per_bohr"}, "is not the axes' unit Ry_per_bohr"),
    ({"x__unit": "Ry_per_bohr", "y__unit": "Ry_per_bohr", "metric__unit": "Ry_per_bohr"},
     r"codes declare \['eV_per_A'\] for rmse_F"),
    ({"y__requires": None}, "requires the structure set's sha256"),
    ({"y__requires": {"q_layout": "path"}}, "requires the structure set's sha256"),
    ({"x__requires": {"structure_set": "sha256"}}, "belong on the y axis"),
    ({"operators": ["compute_forces_hf"]}, "does not read exactly Potential and Forces"),
    ({"operators": ["compute_fc2_finite_displacement"]}, "does not read exactly"),
])
def test_parity_shape_is_checked(inventory, edits, message):
    with pytest.raises(ValueError, match=message):
        build_plot_bindings(_seed(inventory, "mlip.force-parity", **edits))


def test_a_moved_metric_uid_needs_review(inventory):
    seeds = _seed(inventory, "mlip.force-parity")
    seeds["plots"][0]["metric"]["node_uid"] = "0" * 64
    with pytest.raises(ValueError, match="re-review required"):
        build_plot_bindings(seeds)


@pytest.mark.parametrize("plot_id, edit", [
    ("phonon.dos", lambda p: p["x"].update(source="reference")),
    ("dft.energy-volume", lambda p: p["y"].update(source="model")),
    ("md.msd", lambda p: p.update(metric={"node": "Diffusivity", "field": "D", "label": "D",
                                          "unit": "cm2_per_s", "node_uid": "0" * 64})),
])
def test_source_and_metric_belong_to_a_parity_plot(inventory, plot_id, edit):
    seeds = _seed(inventory, plot_id)
    edit(seeds["plots"][0])
    with pytest.raises(ValueError, match="belong to a parity plot"):
        build_plot_bindings(seeds)


def test_schema_guards_source_and_a_published_metric(inventory, built):
    with pytest.raises(jsonschema.ValidationError):
        build_plot_bindings(_seed(inventory, "mlip.force-parity", y__source="potential"))
    for requires in ({"structure_set": "sha256", "q_layout": "path"}, {}):
        with pytest.raises(jsonschema.ValidationError):
            build_plot_bindings(_seed(inventory, "mlip.force-parity", y__requires=requires))
    stray = copy.deepcopy(built)
    next(p for p in stray["plots"] if p["id"] == "phonon.dos")["x"]["source"] = "reference"
    with pytest.raises(ValueError, match="source belongs to a parity plot"):
        validate_plot_bindings(stray)
    bad = copy.deepcopy(built)
    next(p for p in bad["plots"] if p["relation"] == "parity")["metric"].pop("dimension")
    with pytest.raises(ValueError, match="built metric"):
        validate_plot_bindings(bad)


def test_lookup_lists_a_parity_plot_under_its_metric():
    for element, kind in (("PotentialForceFitError", "node"), ("Forces", "node"),
                          ("compute_potential_force_fit_error", "edge")):
        assert [p["id"] for p in plot_bindings_for(element, kind=kind)] == ["mlip.force-parity"]


@pytest.mark.parametrize("nodes, operators, expected", [
    (["Potential", "Forces", "PotentialForceFitError"], None, ["mlip.force-parity"]),
    (["Forces", "PotentialForceFitError"], None, ["mlip.force-parity"]),
    (["Forces", "PotentialForceFitError"], ["compute_potential_force_fit_error"],
     ["mlip.force-parity"]),
    (["Forces"], ["compute_potential_force_fit_error"], []),
    (["Forces", "Potential"], ["compute_potential_force_fit_error"], []),
    (["Forces", "PotentialForceFitError"], ["compute_forces_hf"], []),
    (["PotentialForceFitError"], None, []),
])
def test_parity_needs_its_metric_recorded(nodes, operators, expected):
    """Naming the operator is not enough: a run without a recorded fit error gets no parity."""
    got = plot_bindings_for_path(nodes, operators=operators)
    assert [p["id"] for plots in got.values() for p in plots] == expected


def test_parity_moves_no_other_plot_for_any_code(monkeypatch):
    """Every code's covers list resolves the same non-parity plots with the parity plot and
    its metric rule as without them, and GPUMD's Forces adds only the parity plot."""
    payload = plot_bindings_module._packaged_bindings()
    others = {**payload, "plots": [p for p in payload["plots"] if p["relation"] != "parity"]}

    def resolve(nodes, bindings):
        monkeypatch.setattr(plot_bindings_module, "_packaged_bindings", lambda: bindings)
        return {role: [p["id"] for p in plots]
                for role, plots in plot_bindings_for_path(nodes).items()}

    parity = set()
    codes = sorted((_ROOT / "index/codes").glob("*.json"))
    assert len(codes) == 51
    for path in codes:
        nodes = sorted({row["node"] for row in json.loads(path.read_text())["covers"]})
        with_parity = resolve(nodes, payload)
        kept = {role: [i for i in ids if i != "mlip.force-parity"]
                for role, ids in with_parity.items()}
        assert kept == resolve(nodes, others), path.stem
        if kept != with_parity:
            parity.add(path.stem)
        if path.stem == "gpumd":
            assert resolve([n for n in nodes if n != "Forces"], payload) == kept
    assert parity == {"allegro", "gpumd", "nequip"}


_GK = "ThermalConductivity[transport_model=green_kubo]"
_TBC = "InterfaceConductance[transport_model=nemd]"


def _plot(plot_id: str) -> dict:
    return next(p for p in plot_bindings_module._packaged_bindings()["plots"]
                if p["id"] == plot_id)


def _run(node, value, conditions, *, x=None, material="Si", code="gpumd"):
    values = {node: value} | (x or {})
    return {"material": material, "code": code, "conditions": conditions, "values": values}


@pytest.mark.parametrize("nodes, plot_id", [
    ([_GK], "md.kappa-temperature-gk"),
    ([_TBC], "md.interface-conductance-temperature"),
    (["ThermalConductivity[bte_solver=rta]"], "phonon.kappa-temperature-rta"),
    (["ThermalConductivity[bte_solver=direct_inverse]"], "phonon.kappa-temperature"),
    (["MolarHeatCapacity"], "phonon.heat-capacity-temperature"),
    (["MolarHelmholtzFreeEnergy"], "phonon.free-energy-temperature"),
    (["MolarEntropy"], "phonon.entropy-temperature"),
    (["MolarInternalEnergy"], "phonon.internal-energy-temperature"),
    (["TotalEnergy", "BulkModulus"], "dft.energy-volume"),
    (_COMPOSITE + ["DepolarizationFactor"], "materials.composite-kappa"),
    (["CureConversion", "GlassTransitionTemperature"], "materials.cure-tg"),
    (["SetVoltage"], "device.vset-barrier"),
])
def test_every_sweep_resolves_from_its_records(nodes, plot_id):
    """The two MD sweeps resolve from the one node their runs record, and the
    earlier sweeps resolve as before."""
    got = plot_bindings_for_path(nodes)
    assert plot_id in [p["id"] for plots in got.values() for p in plots]


def test_the_md_sweeps_state_their_caveats(built):
    plots = {p["id"]: p for p in built["plots"]}
    assert len(plots) == 24
    gk, tbc = plots["md.kappa-temperature-gk"], plots["md.interface-conductance-temperature"]
    assert gk["y"]["reduce"] == {"rule": "mean_diagonal", "indices": ["alpha", "beta"]}
    assert (gk["x"]["scale"], gk["y"]["scale"], gk["y"]["unit"]) == ("log", "log", "W_per_m_per_K")
    assert (tbc["x"]["scale"], tbc["y"]["scale"]) == ("linear", "linear")
    assert (tbc["x"]["unit"], tbc["y"]["unit"]) == ("kelvin", "MW_per_m2_k")
    assert "references" not in gk and "references" not in tbc
    assert "k_B T" in gk["why"] and "645 K" in gk["why"] and "one component" in gk["why"]
    assert "k_B T" in tbc["why"] and "delta_T_K (60 K" in tbc["why"]
    assert "cross-section (nx, ny) split curves" in tbc["why"]


def test_runs_join_on_material_code_and_conditions_with_numbers_by_value():
    gk = _plot("md.kappa-temperature-gk")
    base = {"potential_sha256": "a" * 64, "atoms_per_cell": 8, "conv": 1e-8, "shc": 1}
    runs = [
        _run(_GK, 1.0, {**base, "temperature_K": 300}),
        _run(_GK, 2.0, {**base, "atoms_per_cell": 8.0, "temperature_K": 300.0}),
        _run(_GK, 3.0, {**base, "T": "500 K"}),
        _run(_GK, 4.0, {**base, "temperature_K": 700}, code="lammps"),
        _run(_GK, 5.0, {**base, "conv": 1e-10, "temperature_K": 700}),
        _run(_GK, 6.0, {**base, "shc": True, "temperature_K": 700}),
    ]
    got = sweep_curves(runs, gk)
    assert got["unplaced"] == []
    by_points = sorted(([p["runs"] for p in c["points"]], c["code"], c["drawable"])
                       for c in got["curves"])
    assert by_points == [([[0, 1], [2]], "gpumd", True), ([[3]], "lammps", False),
                         ([[4]], "gpumd", False), ([[5]], "gpumd", False)]
    first = next(c for c in got["curves"] if len(c["points"]) == 2)
    assert first["points"][0] == {"x": 300.0, "y": [1.0, 2.0], "runs": [0, 1], "y_mean": 1.5}
    assert "temperature_K" not in first["conditions"] and "T" not in first["conditions"]


def test_runs_a_sweep_cannot_place_are_named():
    gk = _plot("md.kappa-temperature-gk")
    runs = [
        _run(_GK, 1.0, {"temperature_K": 300}, code=""),
        _run(_GK, 1.0, {"temperature_K": 300}, material=""),
        _run(_GK, True, {"temperature_K": 300}),
        _run(_GK, 1.0, {"temperature_K": 300, "component": "zz"}),
        _run(_GK, 1.0, {"temperature_K": "room temperature"}),
        _run(_GK, 1.0, {"temperature_K": 300, "T": 301}),
        _run(_GK, 1.0, {"temperature_K": 300, "component": "mean_diagonal"}),
    ]
    got = sweep_curves(runs, gk)
    assert [(u["run"], u["reason"]) for u in got["unplaced"]] == [
        (0, "no code"), (1, "no material"), (2, f"no number for {_GK}"),
        (3, "component 'zz' is one element, not the mean"),
        (4, "no number for Temperature"), (5, "no number for Temperature")]
    assert [p["runs"] for c in got["curves"] for p in c["points"]] == [[6]]
    with pytest.raises(ValueError, match="not a sweep"):
        sweep_curves(runs, _plot("phonon.dos"))


def test_lead_length_and_cross_section_split_interface_curves():
    tbc = _plot("md.interface-conductance-temperature")
    base = {"interface_name": "Si/Ge", "lead_length_nm": 20, "nx": 4, "ny": 4,
            "delta_T_K": 60, "potential_sha256": "b" * 64}
    runs = [_run(_TBC, 300.0, {**base, "temperature_K": t}) for t in (100, 200, 300)]
    runs += [_run(_TBC, 250.0, {**base, "lead_length_nm": 40, "temperature_K": 300}),
             _run(_TBC, 260.0, {**base, "nx": 6, "temperature_K": 300})]
    curves = sweep_curves(runs, tbc)["curves"]
    assert sorted(len(c["points"]) for c in curves) == [1, 1, 3]
    assert [p["x"] for c in curves if c["drawable"] for p in c["points"]] == [100, 200, 300]


def test_x_of_the_earlier_sweeps():
    """FillerVolumeFraction and MigrationBarrier are sources, read from a recorded
    value or from a condition the binding names. CureConversion is derived, so
    only a recorded value places it, and the conditions that set it leave the key."""
    composite = _plot("materials.composite-kappa")
    k = "ThermalConductivity[effective_medium=nan,orientation=random]"
    runs = [_run(k, 0.3 + f, {"f": f, "km_W_per_mK": 0.2}, code="composite_emt")
            for f in (0.05, 0.1)]
    runs.append(_run(k, 0.5, {"km_W_per_mK": 0.2}, code="composite_emt"))
    got = sweep_curves(runs, composite)
    assert got["unplaced"] == [{"run": 2, "reason": "no number for FillerVolumeFraction"}]
    curve, = got["curves"]
    assert [p["x"] for p in curve["points"]] == [0.05, 0.1] and "f" not in curve["conditions"]
    # a recorded slot with no number never falls back to f
    bad = _run(k, 0.4, {"f": 0.1}, x={"FillerVolumeFraction": None}, code="composite_emt")
    assert sweep_curves([bad], composite)["unplaced"] == [
        {"run": 0, "reason": "the recorded FillerVolumeFraction is not a finite number"}]

    cure = _plot("materials.cure-tg")
    runs = [_run("GlassTransitionTemperature", 300.0 + 100 * a,
                 {"hold_time_s": 600 * (n + 1), "tg_params_sha256": "c" * 64},
                 x={"CureConversion": a}, code="cure_kinetics")
            for n, a in enumerate((0.2, 0.5, 0.8))]
    runs.append(_run("GlassTransitionTemperature", 400.0,
                     {"hold_time_s": 600, "tg_params_sha256": "d" * 64},
                     x={"CureConversion": 0.5}, code="cure_kinetics"))
    runs.append(_run("GlassTransitionTemperature", 400.0,
                     {"hold_time_s": 600, "tg_params_sha256": "c" * 64, "CureConversion": 0.4},
                     code="cure_kinetics"))
    got = sweep_curves(runs, cure)
    assert sorted(len(c["points"]) for c in got["curves"]) == [1, 3]
    assert got["unplaced"] == [{"run": 4, "reason": "no number for CureConversion"}]
    assert all("hold_time_s" not in c["conditions"] for c in got["curves"])

    vset = _plot("device.vset-barrier")
    runs = [_run("SetVoltage", 5.0, {"calibration": "mos2", "temperature_k": 300},
                 code="kmc_device")]
    assert sweep_curves(runs, vset)["unplaced"][0]["reason"] == "no number for MigrationBarrier"
    runs = [_run("SetVoltage", v, {"temperature_k": 300}, x={"MigrationBarrier": e},
                 code="kmc_device") for v, e in ((5.0, 1.0), (7.0, 1.2))]
    assert sweep_curves(runs, vset)["curves"][0]["drawable"]


def test_an_absent_component_and_mean_diagonal_share_a_curve():
    """Under a mean_diagonal y, no component and component mean_diagonal are the
    same quantity, so they join one line."""
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {"temperature_K": 400}),
            _run(_GK, 2.0, {"temperature_K": 300, "component": "mean_diagonal"})]
    curve, = sweep_curves(runs, gk)["curves"]
    assert curve["drawable"] and curve["conditions"] == {}


def test_each_join_branch_holds():
    gk, tbc = _plot("md.kappa-temperature-gk"), _plot("md.interface-conductance-temperature")
    # the material is in the key
    two = sweep_curves([_run(_GK, 1.0, {"temperature_K": 300}, material="Si"),
                        _run(_GK, 1.0, {"temperature_K": 400}, material="Ge")], gk)
    assert sorted(c["material"] for c in two["curves"]) == ["Ge", "Si"]
    # the component check belongs to a mean_diagonal y only
    placed = sweep_curves([_run(_TBC, 300.0, {"temperature_K": 300, "component": "zz"})], tbc)
    assert placed["unplaced"] == [] and placed["curves"][0]["conditions"] == {"component": "zz"}
    # a NaN or infinite y is not placed, and neither is a NaN condition or a huge integer
    bad = sweep_curves([_run(_GK, float("nan"), {"temperature_K": 300}),
                        _run(_GK, float("inf"), {"temperature_K": 300}),
                        _run(_GK, 1.0, {"temperature_K": 300, "a": float("nan")}),
                        _run(_GK, 1.0, {"temperature_K": 300, "a": [1, 10 ** 400]})], gk)
    assert [u["run"] for u in bad["unplaced"]] == [0, 1, 2, 3] and bad["curves"] == []
    assert bad["unplaced"][2]["reason"] == "a condition is not JSON: nan is not a finite number"
    assert bad["unplaced"][3]["reason"] == "a condition holds a number no double can hold"
    # x is read from the first key of x.conditions the run states
    composite = copy.deepcopy(_plot("materials.composite-kappa"))
    composite["x"]["conditions"] = ["f", "phi"]
    k = "ThermalConductivity[effective_medium=nan,orientation=random]"
    run = _run(k, 0.4, {"f": 0.05, "phi": 0.3}, code="composite_emt")
    curve, = sweep_curves([run], composite)["curves"]
    assert curve["points"][0]["x"] == 0.05
    # numbers compare by value inside arrays and objects too
    nested = sweep_curves([_run(_GK, 1.0, {"temperature_K": 300, "cell": [8, {"n": 2}]}),
                           _run(_GK, 2.0, {"temperature_K": 400, "cell": [8.0, {"n": 2.0}]})], gk)
    assert len(nested["curves"]) == 1 and nested["curves"][0]["drawable"]


def test_curves_are_ordered_by_the_canonical_json_of_their_key():
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {"temperature_K": 300}, material=m, code=c)
            for m, c in (("Si", "gpumd"), ("Bob's", "gpumd"), ("Bob(s", "gpumd"), ("Al", "lammps"),
                         ("Al", "gpumd"), ("Zr", "gpumd"))]
    runs.append(_run(_GK, 1.0, {"temperature_K": 300, "potential": "ü"}, material="Si"))
    curves = sweep_curves(runs, gk)["curves"]
    keys = [json.dumps({"code": c["code"], "conditions": c["conditions"],
                        "material": c["material"]},
                       sort_keys=True, separators=(",", ":"), ensure_ascii=False) for c in curves]
    assert keys == sorted(keys)
    # '"' (U+0022) sorts before '}' (U+007D), so a stated condition comes first.
    # "'" (U+0027) sorts before "(" (U+0028), so "Bob's" precedes "Bob(s". Sorting
    # by the repr of the key would reverse that pair, because repr writes the
    # apostrophe after a backslash, and the backslash (U+005C) sorts after "(".
    assert [(c["code"], c["material"]) for c in curves] == [
        ("gpumd", "Si"), ("gpumd", "Al"), ("gpumd", "Bob's"), ("gpumd", "Bob(s"),
        ("gpumd", "Si"), ("gpumd", "Zr"), ("lammps", "Al")]
    assert curves[0]["conditions"] == {"potential": "ü"}


def test_key_order_does_not_split_a_curve():
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {"temperature_K": 300, "a": 1, "b": {"y": 1, "z": 2}}),
            _run(_GK, 2.0, {"temperature_K": 400, "b": {"z": 2, "y": 1}, "a": 1})]
    curve, = sweep_curves(runs, gk)["curves"]
    assert curve["drawable"]


def test_component_is_an_ordinary_condition_under_a_g_of_t_y():
    tbc = _plot("md.interface-conductance-temperature")
    runs = [_run(_TBC, 300.0, {"temperature_K": 300, "component": "mean_diagonal"}),
            _run(_TBC, 280.0, {"temperature_K": 400})]
    curves = sweep_curves(runs, tbc)["curves"]
    assert [c["conditions"] for c in curves] == [{"component": "mean_diagonal"}, {}]


def test_strings_order_by_utf16_code_units():
    """Above U+FFFF a character is a surrogate pair, D800 to DFFF, which sorts below
    U+FF21 in UTF-16 and above it by code point. The order is UTF-16, the order of
    JavaScript's default sort and string compare."""
    canonical = plot_bindings_module._canonical_json
    assert canonical({"Ａ": 2, "😀": 1, "a": {"Ａ": 0, "😀": 0}}) == \
        '{"a":{"😀":0,"Ａ":0},"😀":1,"Ａ":2}'
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {"temperature_K": 300}, material=m) for m in ("Ａ", "😀")]
    assert [c["material"] for c in sweep_curves(runs, gk)["curves"]] == ["😀", "Ａ"]


def test_canonical_json_matches_a_javascript_mirror():
    """A mirror written from the README alone: Object.keys().sort(), JSON.stringify for
    strings, booleans and null, String(number) for numbers."""
    from node_runner import run_module
    cases = [{"Ａ": 2, "😀": 1, "b": [8, 8.5, {"z": 1e21, "a": 1e-7}], "c": None, "d": True},
             {"cell": [8.0, 8, 8], "x": -0.0, "y": 0.1 + 0.2, "s": "ü\u2028\n\""},
             {"n": 2 ** 53 + 1, "m": 5e-324, "k": 1.7976931348623157e308}]
    script = """
import { readFileSync } from "node:fs";
const c = (v) => v === null || typeof v !== "object" ? (typeof v === "number" ? String(v) : JSON.stringify(v))
  : Array.isArray(v) ? "[" + v.map(c).join(",") + "]"
  : "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + c(v[k])).join(",") + "}";
console.log(JSON.stringify(JSON.parse(readFileSync(0, "utf8")).map(c)));
"""
    js = json.loads(run_module(script, json.dumps(cases)))
    assert js == [plot_bindings_module._canonical_json(v) for v in cases]


def test_a_condition_with_no_canonical_json_is_unplaced_not_raised():
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {"temperature_K": 300, "a": {1: 2, "b": 3}}),
            _run(_GK, 1.0, {"temperature_K": 300, 7: "x"}),
            _run(_GK, 1.0, {"temperature_K": 300, "a": {1}})]
    out = sweep_curves(runs, gk)
    assert out["curves"] == [] and [u["reason"] for u in out["unplaced"]] == [
        "a condition object has the key 1, which is not a string",
        "a condition object has the key 7, which is not a string",
        "a condition is not JSON: set has no JSON form"]


def test_a_recorded_temperature_at_or_below_0_k_is_refused():
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {}, x={"Temperature": t}) for t in (0.0, -5.0, 300.0)]
    out = sweep_curves(runs, gk)
    assert [u["run"] for u in out["unplaced"]] == [0, 1]
    assert [u["reason"] for u in out["unplaced"]] == ["Temperature at or below 0 K"] * 2
    assert [p["x"] for p in out["curves"][0]["points"]] == [300.0]


def test_a_recorded_x_of_0_places_on_a_sweep_that_is_not_temperature():
    composite = _plot("materials.composite-kappa")
    k = "ThermalConductivity[effective_medium=nan,orientation=random]"
    runs = [_run(k, 0.2 + f, {"km_W_per_mK": 0.2}, x={"FillerVolumeFraction": f},
                 code="composite_emt") for f in (0.0, 0.1)]
    out = sweep_curves(runs, composite)
    assert out["unplaced"] == []
    assert [p["x"] for p in out["curves"][0]["points"]] == [0.0, 0.1]


def test_a_recorded_x_that_is_not_a_finite_number_never_falls_back():
    gk = _plot("md.kappa-temperature-gk")
    bad = (None, float("nan"), "0 K", True, 10 ** 400)
    runs = [_run(_GK, 1.0, {"temperature_K": 300}, x={"Temperature": t}) for t in bad]
    runs.append(_run(_GK, 1.0, {"temperature_K": 300}))
    out = sweep_curves(runs, gk)
    assert [(u["run"], u["reason"]) for u in out["unplaced"]] == [
        (i, "the recorded Temperature is not a finite number") for i in range(len(bad))]
    assert [p["runs"] for c in out["curves"] for p in c["points"]] == [[len(bad)]]


_X_CONDITIONS = {
    "dft.energy-volume": ["cell_volume_a3"],
    "device.vset-barrier": [],
    "materials.composite-kappa": ["f"],
    "materials.cure-tg": ["hold_time_s", "CureConversion"],
}


def test_each_sweep_names_the_conditions_that_set_its_x():
    """The list is the binding's, from what the live engines state: qe_pw_structure
    states cell_volume_a3, composite_emt f, the cure hold its hold time, and no
    engine states a migration barrier. A Temperature x takes exactly the pair that
    omai.derived.temperature_k reads. No other plot and no y axis carries a list."""
    for plot in plot_bindings_module._packaged_bindings()["plots"]:
        if plot["relation"] != "sweep":
            assert "conditions" not in plot["x"] and "conditions" not in plot["y"], plot["id"]
        elif plot["x"]["node"] == "Temperature":
            assert plot["x"]["conditions"] == ["temperature_K", "T"], plot["id"]
        else:
            assert plot["x"]["conditions"] == _X_CONDITIONS[plot["id"]], plot["id"]
    with pytest.raises(TypeError):
        sweep_curves([], _plot("materials.composite-kappa"), x_keys=("seed",))


@pytest.mark.parametrize("edit, error, message", [
    (lambda p: p["x"].pop("conditions"), ValueError, "names the conditions that set x"),
    (lambda p: p["x"].update(conditions=["f", "f"]), jsonschema.ValidationError, "non-unique"),
    (lambda p: p["x"].update(conditions=[""]), jsonschema.ValidationError, "non-empty"),
    (lambda p: p["x"].update(conditions="f"), jsonschema.ValidationError, "not of type"),
    (lambda p: p["y"].update(conditions=["f"]), ValueError,
     "conditions belong on the x axis of a sweep"),
])
def test_the_build_refuses_a_bad_x_conditions_list(edit, error, message):
    seeds = copy.deepcopy(plot_bindings_module._read_resource("plot_binding_seeds.json"))
    edit(next(p for p in seeds["plots"] if p["id"] == "materials.composite-kappa"))
    with pytest.raises(error, match=message):
        build_plot_bindings(seeds)


@pytest.mark.parametrize("plot_id, conditions, message", [
    ("md.kappa-temperature-gk", ["temperature_K"], "exactly"),
    ("md.kappa-temperature-gk", ["T", "temperature_K"], "exactly"),
    ("md.kappa-temperature-gk", ["temperature_K", "T", "seed"], "exactly"),
    ("phonon.dos", ["f"], "conditions belong on the x axis of a sweep"),
])
def test_the_build_refuses_conditions_that_do_not_set_x(plot_id, conditions, message):
    seeds = copy.deepcopy(plot_bindings_module._read_resource("plot_binding_seeds.json"))
    next(p for p in seeds["plots"] if p["id"] == plot_id)["x"]["conditions"] = conditions
    with pytest.raises(ValueError, match=message):
        build_plot_bindings(seeds)


def test_sweep_curves_refuses_a_binding_without_its_list():
    gk = copy.deepcopy(_plot("md.kappa-temperature-gk"))
    gk["x"]["conditions"] = ["temperature_K", "T", "seed"]
    with pytest.raises(ValueError, match="exactly"):
        sweep_curves([], gk)
    del gk["x"]["conditions"]
    with pytest.raises(ValueError, match="names the conditions that set x"):
        sweep_curves([], gk)


def test_a_stated_seed_splits_the_curve():
    gk = _plot("md.kappa-temperature-gk")
    runs = [_run(_GK, 1.0, {"temperature_K": t, "seed": s}) for t, s in ((300, 1), (400, 2))]
    runs.append(_run(_GK, 1.0, {"seed": 3}))
    out = sweep_curves(runs, gk)
    assert [c["conditions"] for c in out["curves"]] == [{"seed": 1}, {"seed": 2}]
    assert out["unplaced"] == [{"run": 2, "reason": "no number for Temperature"}]


def test_y_mean_sums_left_to_right_in_run_order():
    """Exact bits, the same on Python 3.11 and in JavaScript. Ten 0.1 add to
    0.9999999999999999. 1e16 + 1.0 lies halfway between two doubles 2 apart
    and rounds to the even one, 1e16, so the three replicas add to 0.0. Python
    3.12's compensated sum() would give 0.1 and 1/3."""
    gk = _plot("md.kappa-temperature-gk")
    tenth = sweep_curves([_run(_GK, 0.1, {"temperature_K": 300}) for _ in range(10)], gk)
    assert tenth["curves"][0]["points"][0]["y_mean"].hex() == (0.09999999999999999).hex()
    runs = [_run(_GK, y, {"temperature_K": 300}) for y in (1e16, 1.0, -1e16)]
    point = sweep_curves(runs, gk)["curves"][0]["points"][0]
    assert point["y"] == [1e16, 1.0, -1e16] and point["y_mean"] == 0.0
    # the order is the runs': (-1e16, 1e16, 1.0) cancels first and keeps the 1.0
    runs = [_run(_GK, y, {"temperature_K": 300}) for y in (-1e16, 1e16, 1.0)]
    assert sweep_curves(runs, gk)["curves"][0]["points"][0]["y_mean"] == 1.0 / 3


def test_the_packaged_file_keeps_x_conditions_on_sweeps_only():
    payload = copy.deepcopy(plot_bindings_module._packaged_bindings())
    sweep = next(p for p in payload["plots"] if p["id"] == "materials.composite-kappa")
    del sweep["x"]["conditions"]
    with pytest.raises(ValueError, match="only a sweep plot, names the conditions"):
        validate_plot_bindings(payload)
    payload = copy.deepcopy(plot_bindings_module._packaged_bindings())
    next(p for p in payload["plots"] if p["id"] == "phonon.dos")["x"]["conditions"] = []
    with pytest.raises(ValueError, match="only a sweep plot, names the conditions"):
        validate_plot_bindings(payload)
    payload = copy.deepcopy(plot_bindings_module._packaged_bindings())
    next(p for p in payload["plots"] if p["id"] == "md.kappa-temperature-gk")["x"]["conditions"] = ["T"]
    with pytest.raises(ValueError, match="exactly"):
        validate_plot_bindings(payload)
