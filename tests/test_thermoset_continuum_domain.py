"""Tests for the thermoset-continuum domain (chemo-rheology, DMA, CLT, LFA metrology)."""
from __future__ import annotations

import numpy as np
import pytest
import sympy as sp

from omai.map_data import DOMAINS
from omai.operator.dimcheck import SYMBOL_DIMENSIONS, dimension_of, dimensional_report
from omai.operator.dimensions import (
    DYNAMIC_VISCOSITY,
    ENERGY,
    ENERGY_PER_LENGTH_CUBED,
    ENERGY_PER_TEMPERATURE,
    MASS,
    SPECIFIC_ENERGY,
    SPECIFIC_HEAT_CAPACITY,
    TIME,
)
from omai.operator.identity import node_id
from omai.operator.validate import validate_dag
from omai.representation.executor import ExternalSolveRequired, apply_edge, operator_form_spec
from omai.representation.instance import Representation
from omai.representation.units import conversion_factor, dimension_si_scale
from omai.thermoset_continuum import celsius_to_kelvin, kelvin_to_celsius
from omai.thermoset_continuum.operator import EDGES, NODES
from omai.thermoset_continuum.operator import edges as tc_edges
from omai.thermoset_continuum.operator import nodes as tc_nodes


def _rep(space, val: float) -> Representation:
    return Representation(operator_form_spec(space), space.fields[0].name, np.asarray(val, dtype=float), is_operator=True)


def test_dimensions_units_and_affine_temperature() -> None:
    assert DYNAMIC_VISCOSITY == ENERGY_PER_LENGTH_CUBED * TIME
    assert SPECIFIC_ENERGY == ENERGY / MASS
    assert SPECIFIC_HEAT_CAPACITY == ENERGY_PER_TEMPERATURE / MASS

    assert abs(conversion_factor("mPa_s", "Pa_s") - 1e-3) < 1e-15
    assert abs(conversion_factor("J_per_g", "J_per_kg") - 1e3) < 1e-12
    assert abs(conversion_factor("J_per_g_K", "J_per_kg_K") - 1e3) < 1e-12
    assert abs(conversion_factor("s", "picosecond") - 1e12) < 1e-3
    assert abs(conversion_factor("per_s", "linear_THz") - 1e-12) < 1e-24
    for dim in (DYNAMIC_VISCOSITY, SPECIFIC_ENERGY, SPECIFIC_HEAT_CAPACITY):
        assert dimension_si_scale(dim) == 1.0

    assert celsius_to_kelvin(-273.15) == 0.0
    assert abs(celsius_to_kelvin(180.0) - 453.15) < 1e-12
    assert abs(kelvin_to_celsius(453.15) - 180.0) < 1e-12
    for bad in (-273.16, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            celsius_to_kelvin(bad)
    for bad in (-0.01, float("nan"), False):
        with pytest.raises(ValueError):
            kelvin_to_celsius(bad)


def test_dma_uid_distinctness_and_dag_validity() -> None:
    dma_nodes = (
        tc_nodes.STORAGE_MODULUS_TENSILE,
        tc_nodes.LOSS_MODULUS_TENSILE,
        tc_nodes.LOSS_FACTOR_TENSILE,
        tc_nodes.STORAGE_MODULUS_FLEXURAL,
        tc_nodes.LOSS_MODULUS_FLEXURAL,
        tc_nodes.LOSS_FACTOR_FLEXURAL,
        tc_nodes.STORAGE_MODULUS_SHEAR,
        tc_nodes.LOSS_MODULUS_SHEAR,
        tc_nodes.LOSS_FACTOR_SHEAR,
    )
    assert len({node_id(n) for n in dma_nodes}) == 9
    assert len(NODES) == 20 and len(EDGES) == 18

    all_nodes = [n for d in DOMAINS for n in d.nodes]
    all_edges = [e for d in DOMAINS for e in d.edges]
    assert validate_dag(all_nodes, all_edges) == []


def test_primary_and_auxiliary_dimensional_exactness() -> None:
    all_nodes = [n for d in DOMAINS for n in d.nodes]
    report = dimensional_report(tuple(all_nodes), tuple(EDGES))
    assert report["skipped"] == [] and report["violation"] == []
    assert len(report["ok"]) == len(EDGES)

    for op in EDGES:
        for aux in op.auxiliary_formulas:
            assert isinstance(aux, sp.Eq)
            lhs = dimension_of(aux.lhs, SYMBOL_DIMENSIONS)
            rhs = dimension_of(aux.rhs, SYMBOL_DIMENSIONS)
            assert lhs is not None and rhs is not None and lhs == rhs


def test_five_native_edges_and_thirteen_external_edges() -> None:
    native = [op for op in EDGES if op.is_executable_in_sympy]
    external = [op for op in EDGES if not op.is_executable_in_sympy]
    assert len(native) == 5 and len(external) == 13

    assert abs(float(apply_edge(tc_edges.cox_merz_steady_oscillatory_limit, _rep(tc_nodes.DYNAMIC_VISCOSITY_NODE, 42.5)).data) - 42.5) < 1e-14
    assert abs(float(apply_edge(tc_edges.isotropic_volumetric_from_linear_cte, _rep(tc_nodes.LINEAR_THERMAL_EXPANSION, 6.5e-5)).data) - 3.0 * 6.5e-5) < 1e-16

    for op, sp_st, sp_ls in (
        (tc_edges.dma_loss_factor_tensile, tc_nodes.STORAGE_MODULUS_TENSILE, tc_nodes.LOSS_MODULUS_TENSILE),
        (tc_edges.dma_loss_factor_flexural, tc_nodes.STORAGE_MODULUS_FLEXURAL, tc_nodes.LOSS_MODULUS_FLEXURAL),
        (tc_edges.dma_loss_factor_shear, tc_nodes.STORAGE_MODULUS_SHEAR, tc_nodes.LOSS_MODULUS_SHEAR),
    ):
        assert abs(float(apply_edge(op, _rep(sp_st, 2.5e9), _rep(sp_ls, 0.25e9)).data) - 0.1) < 1e-15

    for op in external:
        with pytest.raises(ExternalSolveRequired):
            apply_edge(op)
