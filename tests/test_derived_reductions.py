"""derived_from: the reduction table, the condition rules and the record shape."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from omai.derived import electronic_runs, load_table, run_identity, temperature_k
from omai.lineages import lineage_id
from omai.map_data import _domains, build_graph_dict, build_instances, record_instance
from omai.thermodynamic_identities.operator.edges import (
    contract_power_factor,
    contract_zt,
    sum_thermal_conductivity,
)

ROOT = Path(__file__).resolve().parents[1]
DOMAINS = _domains()
LIVE_UIDS = {link["op"]: link["uid"] for link in build_graph_dict(DOMAINS)["links"]}
AMSET = {"doping": "1e19 cm^-3", "method": "bte_mrta", "scattering": "ADP,IMP",
         "code": "amset 0.5.1"}
PF_OUT = {**AMSET, "T": 300, "component": "mean_window"}


def _write(tmp_path, variable, value, units, conditions, *, ref="amset:run-1",
           derived_from=None, material="Bi2Te3", configuration=None, simulation=None):
    path = record_instance(domains=DOMAINS, variable=variable, material=material,
                           value=value, units=units, source_kind="simulation",
                           source_ref=ref, conditions=conditions,
                           derived_from=derived_from, configuration=configuration,
                           simulation=simulation, instances_dir=tmp_path)
    return json.loads(path.read_text())["id"]


def _derived(op, *inputs):
    return {"operator": op, "operator_uid": LIVE_UIDS[op], "inputs": list(inputs)}


def _pf_inputs(tmp_path, *, seebeck_ref="amset:run-1", sigma_sim=None, seebeck_sim=None,
               **seebeck_override):
    sigma = _write(tmp_path, "ElectricalConductivity[carrier=electronic]", 1.0e5, "S/m",
                   {**AMSET, "T": 300, "component": "mean_window"}, simulation=sigma_sim)
    seebeck = _write(tmp_path, "SeebeckCoefficient", -200.0, "muV/K",
                     {**AMSET, "T": 300, "component": "mean_window", **seebeck_override},
                     ref=seebeck_ref, simulation=seebeck_sim)
    return sigma, seebeck


def _pf(tmp_path, sigma, seebeck, **override):
    return _write(tmp_path, "PowerFactor", 4.0e-3, "W/(m K^2)", {**PF_OUT, **override},
                  ref="omai:contract_power_factor",
                  derived_from=_derived("contract_power_factor", sigma, seebeck))


def _total_inputs(tmp_path, *, lattice_extra=None, electronic_extra=None,
                  lattice_config=None, electronic_config=None, electronic_ref="amset:run-1",
                  electronic_sim=None):
    lattice = _write(tmp_path, "ThermalConductivity[bte_solver=direct_inverse]", 1.5,
                     "W/(m K)", {"temperature_K": 300.0, "component": "mean_diagonal",
                                 "method": "bte_direct_inverse", **(lattice_extra or {})},
                     ref="phono3py:run-2", configuration=lattice_config)
    electronic = _write(tmp_path, "ElectronicThermalConductivity", 0.3, "W/(m K)",
                        {**AMSET, "T": "300 K", "component": "mean_window",
                         **(electronic_extra or {})}, configuration=electronic_config,
                        ref=electronic_ref, simulation=electronic_sim)
    return lattice, electronic


def _total(tmp_path, lattice, electronic, *, configuration=None, **override):
    return _write(tmp_path, "ThermalConductivity[contribution=total]", 1.8, "W/(m K)",
                  {**PF_OUT, **override}, ref="omai:sum_thermal_conductivity",
                  derived_from=_derived("sum_thermal_conductivity", lattice, electronic),
                  configuration=configuration)


def _zt(tmp_path, pf, total):
    return _write(tmp_path, "ZT", 0.67, "1", PF_OUT, ref="omai:contract_zt",
                  derived_from=_derived("contract_zt", pf, total))


def _refused(tmp_path, match, **kwargs):
    with pytest.raises(ValueError, match=match):
        build_instances(tmp_path, **kwargs)


def test_table_names_the_live_operator_nodes_and_admits_no_axis_or_wrong_mean():
    table = load_table()
    ops = {op.name: op for op in (contract_power_factor, sum_thermal_conductivity, contract_zt)}
    assert set(table) == set(ops)
    for name, entry in table.items():
        op = ops[name]
        assert entry["output"] == op.outputs[0].name
        # T of contract_zt comes from the conditions, not from an input record
        assert entry["inputs"] == [s.name for s in op.inputs if s.name != "Temperature"]
        assert entry["same_run"] is (name == "contract_power_factor")
        assert entry.get("one_electronic_run", False) is (name != "sum_thermal_conductivity")
        for row in entry["rows"]:
            assert len(row["inputs"]) == len(entry["inputs"])
            assert not {"xx", "yy", "zz"} & {*row["inputs"], row["output"]}
            for node, component in zip(entry["inputs"], row["inputs"], strict=True):
                if node in ("SeebeckCoefficient", "ElectronicThermalConductivity"):
                    assert component != "mean_diagonal"
    assert "held_fixed" in table["contract_power_factor"]["notes"]
    assert "held_fixed" in table["contract_zt"]["notes"]
    # the slots whose electronic run is traced: sigma and S, kappa_e, then PF and the total
    electronic = {name: [entry["inputs"][i] for i in entry["electronic_inputs"]]
                  for name, entry in table.items()}
    assert electronic == {
        "contract_power_factor": ["ElectricalConductivity[carrier=electronic]",
                                  "SeebeckCoefficient"],
        "sum_thermal_conductivity": ["ElectronicThermalConductivity"],
        "contract_zt": ["PowerFactor", "ThermalConductivity[contribution=total]"],
    }


def test_committed_records_build_unchanged_and_derived_from_is_outside_the_id(tmp_path):
    committed = json.loads((ROOT / "docs" / "data" / "instances.json").read_text())
    built = build_instances()
    assert len(built) == 90 and built == committed
    assert not any("derived_from" in e for e in built)
    table = load_table()
    for f in sorted((ROOT / "docs" / "data" / "instances").glob("*.json")):
        rec = json.loads(f.read_text())
        assert rec["id"] == lineage_id(rec["lineage"])
        # no committed record carries derived_from, so each is its own run
        assert electronic_runs(rec, by_id={}, table=table, where=f.name) == {run_identity(rec)}
    sigma, seebeck = _pf_inputs(tmp_path)
    without = _write(tmp_path / "plain", "PowerFactor", 4.0e-3, "W/(m K^2)", PF_OUT,
                     ref="omai:contract_power_factor")
    assert _pf(tmp_path, sigma, seebeck) == without


def test_derived_records_with_matching_inputs_pass(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    pf = _pf(tmp_path, sigma, seebeck)
    # the estimator keys of the lattice and electronic inputs differ by construction
    lattice, electronic = _total_inputs(tmp_path)
    total = _total(tmp_path, lattice, electronic)
    _zt(tmp_path, pf, total)
    built = {e["id"]: e for e in build_instances(tmp_path)}
    assert built[pf]["derived_from"] == _derived("contract_power_factor", sigma, seebeck)
    assert "derived_from" not in built[sigma]


def test_a_second_derivation_of_one_output_lineage_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    _pf(tmp_path, sigma, seebeck)
    other = _write(tmp_path, "SeebeckCoefficient", -200.0, "muV/K",
                   {**AMSET, "T": 300, "component": "mean_window", "doping": "2e19 cm^-3"})
    _pf(tmp_path, sigma, other)
    _refused(tmp_path, "is already held by")


def test_a_component_outside_the_table_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path, component="mean_diagonal")
    _pf(tmp_path, sigma, seebeck)
    _refused(tmp_path, "admits no row")


def test_an_output_component_outside_the_row_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    _pf(tmp_path, sigma, seebeck, component="mean_diagonal")
    _refused(tmp_path, "output component must be mean_window")


@pytest.mark.parametrize("seebeck_t", ["300.5 K", "room temperature"])
def test_inputs_at_another_or_an_unreadable_temperature_are_refused(tmp_path, seebeck_t):
    sigma, seebeck = _pf_inputs(tmp_path, T=seebeck_t)
    _pf(tmp_path, sigma, seebeck)
    _refused(tmp_path, "temperature")


def test_an_output_at_another_temperature_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    _pf(tmp_path, sigma, seebeck, T=400)
    _refused(tmp_path, "not at one temperature")


def test_a_wrong_operator_uid_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    _write(tmp_path, "PowerFactor", 4.0e-3, "W/(m K^2)", PF_OUT, ref="omai:contract_power_factor",
           derived_from={**_derived("contract_power_factor", sigma, seebeck),
                         "operator_uid": LIVE_UIDS["contract_zt"]})
    _refused(tmp_path, "not the live uid")


def test_an_uncommitted_input_or_a_wrong_slot_is_refused(tmp_path):
    sigma, _ = _pf_inputs(tmp_path)
    _pf(tmp_path, sigma, "0" * 64)
    _refused(tmp_path, "no committed instance")
    swapped = tmp_path / "swapped"
    sigma, seebeck = _pf_inputs(swapped)
    _pf(swapped, seebeck, sigma)
    _refused(swapped, "input 0 must be")


def test_an_output_on_another_node_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    lineage = {"node": "ZT", "material": "Bi2Te3", "conditions": PF_OUT,
               "values": {"value": 0.5, "units": "1"}}
    rec = {"id": lineage_id(lineage), "kind": "simulation", "lineage": lineage,
           "source": {"kind": "simulation", "ref": "omai:contract_power_factor", "detail": None},
           "derived_from": _derived("contract_power_factor", sigma, seebeck)}
    (tmp_path / "zt.json").write_text(json.dumps(rec))
    _refused(tmp_path, "produces PowerFactor, not ZT")


def test_power_factor_inputs_from_other_transport_models_are_refused(tmp_path):
    # thermoelectric-power-factor held_fixed: same T, doping, composition and model
    sigma, seebeck = _pf_inputs(tmp_path, method="bte_crta", scattering="constant_tau")
    _pf(tmp_path, sigma, seebeck)
    _refused(tmp_path, "from one run")


def test_a_power_factor_output_with_a_condition_its_inputs_lack_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    _pf(tmp_path, sigma, seebeck, mesh="48x48x48")
    _refused(tmp_path, "from one run")


def test_a_key_on_one_power_factor_input_that_the_output_contradicts_is_refused(tmp_path):
    sigma, _ = _pf_inputs(tmp_path)
    no_doping = {k: v for k, v in AMSET.items() if k != "doping"}
    seebeck = _write(tmp_path, "SeebeckCoefficient", -200.0, "muV/K",
                     {**no_doping, "T": 300, "component": "mean_window"})
    _pf(tmp_path, sigma, seebeck, doping="9e20 cm^-3")
    _refused(tmp_path, "from one run")


def test_a_key_on_one_total_input_must_reach_the_output(tmp_path):
    lattice, electronic = _total_inputs(tmp_path)
    _total(tmp_path, lattice, electronic, doping="9e20 cm^-3")
    _refused(tmp_path, "'doping' differs")


def test_a_key_that_differs_between_inputs_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    pf = _pf(tmp_path, sigma, seebeck)
    lattice, electronic = _total_inputs(tmp_path, electronic_extra={"doping": "2e19 cm^-3"})
    total = _total(tmp_path, lattice, electronic, doping="2e19 cm^-3")
    _write(tmp_path, "ZT", 0.67, "1", PF_OUT, ref="omai:contract_zt",
           derived_from=_derived("contract_zt", pf, total))
    _refused(tmp_path, "'doping' differs")


def test_another_material_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    _write(tmp_path, "PowerFactor", 4.0e-3, "W/(m K^2)", PF_OUT, ref="omai:contract_power_factor",
           derived_from=_derived("contract_power_factor", sigma, seebeck), material="PbTe")
    _refused(tmp_path, "different materials")


def test_an_output_configuration_uid_no_input_carries_is_refused(tmp_path):
    lattice, electronic = _total_inputs(tmp_path)
    _total(tmp_path, lattice, electronic, configuration="a" * 64)
    _refused(tmp_path, "none when no input carries one")
    one = tmp_path / "one"
    lattice, electronic = _total_inputs(one, lattice_config="a" * 64)
    _total(one, lattice, electronic, configuration="a" * 64)
    build_instances(one)


def test_a_zt_whose_power_factor_and_total_come_from_two_amset_runs_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    pf = _pf(tmp_path, sigma, seebeck)
    # equal conditions, so only the run identity tells the two amset runs apart
    lattice, electronic = _total_inputs(tmp_path, electronic_ref="amset:run-3")
    total = _total(tmp_path, lattice, electronic)
    _zt(tmp_path, pf, total)
    _refused(tmp_path, "contract_zt needs its electronic inputs from one run, and they "
                       "trace to 2: source amset:run-1, source amset:run-3")


def test_a_power_factor_from_two_runs_is_refused(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path, seebeck_ref="amset:run-3")
    _pf(tmp_path, sigma, seebeck)
    _refused(tmp_path, "contract_power_factor needs its electronic inputs from one run")


def test_a_power_factor_recorded_by_the_run_is_its_own_electronic_run(tmp_path):
    pf = _write(tmp_path, "PowerFactor", 4.0e-3, "W/(m K^2)", PF_OUT)
    lattice, electronic = _total_inputs(tmp_path)
    _zt(tmp_path, pf, _total(tmp_path, lattice, electronic))
    build_instances(tmp_path)
    other = tmp_path / "other"
    pf = _write(other, "PowerFactor", 4.0e-3, "W/(m K^2)", PF_OUT, ref="amset:run-3")
    lattice, electronic = _total_inputs(other)
    _zt(other, pf, _total(other, lattice, electronic))
    _refused(other, "trace to 2")


def test_the_simulation_backref_names_the_run_before_the_source_ref(tmp_path):
    run_a, run_b = "a" * 64, "b" * 64
    sims = tmp_path / "sims"
    sims.mkdir()
    for rid in (run_a, run_b):
        (sims / f"{rid[:12]}.json").write_text(json.dumps({"id": rid}))

    def chain(where, sigma_sim, seebeck_sim, electronic_sim, electronic_ref="amset:run-1"):
        sigma, seebeck = _pf_inputs(where, sigma_sim=sigma_sim, seebeck_sim=seebeck_sim)
        lattice, electronic = _total_inputs(where, electronic_ref=electronic_ref,
                                            electronic_sim=electronic_sim)
        _zt(where, _pf(where, sigma, seebeck), _total(where, lattice, electronic))

    # one backref over two source refs is one run
    chain(tmp_path / "one", run_a, run_a, run_a, electronic_ref="amset:run-1-kappa")
    build_instances(tmp_path / "one", simulations_dir=sims)
    # one source ref over two backrefs is two runs
    chain(tmp_path / "two", run_a, run_a, run_b)
    _refused(tmp_path / "two", "contract_zt needs its electronic inputs from one run",
             simulations_dir=sims)
    # a backref on some records only does not show one run
    chain(tmp_path / "mixed", run_a, run_a, None)
    _refused(tmp_path / "mixed", "trace to 2", simulations_dir=sims)


@pytest.mark.parametrize("output_config", ["a" * 64, None])
def test_configuration_uids_must_agree_and_reach_the_output(tmp_path, output_config):
    lattice, electronic = _total_inputs(tmp_path, lattice_config="a" * 64,
                                        electronic_config="b" * 64)
    _total(tmp_path, lattice, electronic, configuration=output_config)
    _refused(tmp_path, "configuration uid")
    same = tmp_path / "same"
    lattice, electronic = _total_inputs(same, lattice_config="a" * 64, electronic_config="a" * 64)
    _total(same, lattice, electronic, configuration=output_config)
    if output_config is None:
        _refused(same, "configuration uid")
    else:
        build_instances(same)


def test_the_writer_refuses_a_bad_shape_before_writing(tmp_path):
    sigma, seebeck = _pf_inputs(tmp_path)
    before = sorted(tmp_path.iterdir())
    good = _derived("contract_power_factor", sigma, seebeck)
    bad = [
        {"operator": "contract_power_factor", "inputs": [sigma, seebeck]},
        {**good, "note": "extra"},
        {**good, "inputs": [sigma]},
        {**good, "inputs": [sigma, "x" * 64]},
        {**good, "operator": "sum_linewidths"},
        {**good, "operator_uid": "abc"},
    ]
    for derived_from in bad:
        with pytest.raises(ValueError, match="derived_from"):
            _write(tmp_path, "PowerFactor", 4.0e-3, "W/(m K^2)", {"T": 300},
                   derived_from=derived_from)
    with pytest.raises(ValueError, match="produces PowerFactor"):
        _write(tmp_path, "ZT", 0.5, "1", {"T": 300}, derived_from=good)
    assert sorted(tmp_path.iterdir()) == before


def test_temperature_normaliser():
    assert temperature_k({"T": 300}) == 300.0
    assert temperature_k({"T": " 300.5 K "}) == 300.5
    assert temperature_k({"temperature_K": 77.0, "T": "77 K"}) == 77.0
    for conditions in ({}, {"T": "room temperature"}, {"T": "300K (extrapolated)"},
                       {"T": "300 C"}, {"T": True}, {"T": 0}, {"T": float("nan")},
                       {"temperature_K": 300.0, "T": 301}):
        assert temperature_k(conditions) is None, conditions


def test_temperature_grammar_is_ascii_and_whole_string():
    """The pattern reads as the README states it to a JavaScript mirror: digits are
    0-9, space is a space or a tab, and the match runs to the end of the string."""
    assert temperature_k({"T": "\t300K\t"}) == 300.0
    assert temperature_k({"T": "1e3 K"}) == 1000.0
    for t in ("３００ K", "٣٠٠ K", "300\x1cK", "300\u00a0K", "300 K\n", "300\nK", "\u00a0300 K", "\n300 K", "\u2003300 K", 10 ** 400, -(10 ** 400)):
        assert temperature_k({"T": t}) is None, repr(t)


def test_a_derived_from_loop_is_refused_not_recursed():
    rid = "c" * 64
    rec = {"id": rid, "source": {"ref": "omai:contract_zt"},
           "derived_from": _derived("contract_zt", rid, rid)}
    with pytest.raises(ValueError, match="derived_from loops back to cccccccccccc"):
        electronic_runs(rec, by_id={rid: rec}, table=load_table(), where="w")


@pytest.mark.parametrize("ref", [None, "", "  ", 5, ["amset"], {"run": 1}])
def test_a_source_ref_that_is_not_a_non_empty_string_names_no_run(ref):
    with pytest.raises(ValueError, match="source.ref must be a non-empty string"):
        run_identity({"id": "d" * 64, "source": {"ref": ref}})
