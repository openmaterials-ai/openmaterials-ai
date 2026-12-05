"""Tests for minting schema-valid OpenMaterials SimulationRecords from MCG nep_train metrics."""

from __future__ import annotations

import pytest

from omai.dft_ground_state.operator.nodes import (
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    POTENTIAL_VIRIAL_FIT_ERROR,
)
from omai.lineages import lineage_id
from omai.operator.identity import node_id
from omai.potential_records import build_nep_validation_record
from omai.schema import validate_record


def test_build_nep_validation_record_passes_schema_and_lineage_id() -> None:
    # Synthetic values: the hashes are sha256 of short ASCII labels and the
    # errors are invented. No value comes from a run.
    sample_metrics = {
        "mode": "finetune",
        "elements": ["Cu", "Ni"],
        "zero_shot_comparison": {
            "verdict": "better",
            "n_holdout_frames": 10,
            "f_rmse_diff_meV_per_A": -10.0,
        },
        "members": [
            {
                "k": 0,
                "sha256": "46ff4bc561d18ce4830137d4e9f38caad9b0d0f720fa5140881a043ec1981a38",
                "dataset_sha256": "fb90dd2a68a769c6874256b4d343029384091c9a0d3c96c7f57b14e13c09e962",
                "holdout": {
                    "e_rmse_meV_per_atom": 2.1,
                    "f_rmse_meV_per_A": 50.3,
                    "v_rmse_meV_per_atom": 10.4,
                },
            }
        ],
    }

    rec = build_nep_validation_record(sample_metrics, material="CuNi")
    assert validate_record(rec) == []
    assert rec["id"] == lineage_id(rec["lineage"])
    assert rec["lineage"]["node"] == POTENTIAL_FORCE_FIT_ERROR.name
    assert rec["lineage"]["node_uid"] == node_id(POTENTIAL_FORCE_FIT_ERROR)
    by_var = {r["variable"]: r["value"] for r in rec["results"]}
    assert by_var[POTENTIAL_FORCE_FIT_ERROR.name] == pytest.approx(0.0503)
    assert by_var[POTENTIAL_ENERGY_FIT_ERROR.name] == pytest.approx(0.0021)
    assert by_var[POTENTIAL_VIRIAL_FIT_ERROR.name] == pytest.approx(0.0104)

    # Identical inputs produce identical deterministic SHA-256 record ID
    rec2 = build_nep_validation_record(sample_metrics, material="CuNi")
    assert rec2["id"] == rec["id"]
