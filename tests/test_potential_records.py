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
    sample_metrics = {
        "mode": "finetune",
        "elements": ["Ag", "Al", "Au", "Cu", "Ni", "Pd", "Pt", "Rh"],
        "zero_shot_comparison": {
            "verdict": "better",
            "n_holdout_frames": 64,
            "f_rmse_diff_meV_per_A": -19.6595,
        },
        "members": [
            {
                "k": 0,
                "sha256": "7dbc784c27a3188874ef0cd581035226f16d01ba819084c9cebafc31020bfc07",
                "dataset_sha256": "82c765d81caf1dad9155cebafd38310898076eebfb8b5b96351708d265db8b4b",
                "holdout": {
                    "e_rmse_meV_per_atom": 29.4,
                    "f_rmse_meV_per_A": 84.7,
                    "v_rmse_meV_per_atom": 46.9,
                },
            }
        ],
    }

    rec = build_nep_validation_record(sample_metrics, material="FCC-binary-alloys")
    assert validate_record(rec) == []
    assert rec["id"] == lineage_id(rec["lineage"])
    assert rec["lineage"]["node"] == POTENTIAL_FORCE_FIT_ERROR.name
    assert rec["lineage"]["node_uid"] == node_id(POTENTIAL_FORCE_FIT_ERROR)
    by_var = {r["variable"]: r["value"] for r in rec["results"]}
    assert by_var[POTENTIAL_FORCE_FIT_ERROR.name] == pytest.approx(0.0847)
    assert by_var[POTENTIAL_ENERGY_FIT_ERROR.name] == pytest.approx(0.0294)
    assert by_var[POTENTIAL_VIRIAL_FIT_ERROR.name] == pytest.approx(0.0469)

    # Identical inputs produce identical deterministic SHA-256 record ID
    rec2 = build_nep_validation_record(sample_metrics, material="FCC-binary-alloys")
    assert rec2["id"] == rec["id"]
