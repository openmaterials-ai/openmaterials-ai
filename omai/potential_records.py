"""Build schema-valid OpenMaterials `SimulationRecord` objects for MLIP validation (`nep_train`).

Pins trained interatomic potentials (such as GPUMD NEP89 fine-tunes from MCG `nep_train`)
to the canonical map nodes added in records 290-295:
- `PotentialForceFitError` (eV/A)
- `PotentialEnergyFitError` (eV/atom)
- `PotentialVirialFitError` (eV/atom)

A potential trained or fine-tuned on a caller's labels is the caller's own, so
its fit-error records are the caller's private records and never enter the
public commons. This helper does not mark a record private: the caller of the
helper keeps it out of public paths.
"""

from __future__ import annotations

from typing import Any

from omai.dft_ground_state.operator.nodes import (
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    POTENTIAL_VIRIAL_FIT_ERROR,
)
from omai.lineages import lineage_id
from omai.operator.identity import node_id
from omai.schema import validate_record


def build_nep_validation_record(
    metrics: dict[str, Any],
    *,
    material: str,
    code: str = "gpumd",
    code_version: str = "4.7",
    runner: str = "materialscodegraph",
) -> dict[str, Any]:
    """Convert MCG `nep_train` `train/metrics.json` into a validated `SimulationRecord`."""
    members = metrics.get("members") or []
    if not members or not isinstance(members[0], dict):
        raise ValueError("metrics.members[0] is required to mint a potential validation record")
    m0 = members[0]
    holdout = m0.get("holdout") or {}
    zs_cmp = metrics.get("zero_shot_comparison") or {}
    elements = list(metrics.get("elements") or [])

    f_mev = holdout.get("f_rmse_meV_per_A")
    e_mev = holdout.get("e_rmse_meV_per_atom")
    v_mev = holdout.get("v_rmse_meV_per_atom")
    if not isinstance(f_mev, (int, float)):
        raise ValueError("metrics.members[0].holdout.f_rmse_meV_per_A must be numeric")

    conditions: dict[str, Any] = {
        "code": code,
        "code_version": code_version,
        "mode": str(metrics.get("mode") or "finetune"),
        "elements": ",".join(elements),
        "potential_sha256": str(m0.get("sha256") or ""),
        "dataset_sha256": str(m0.get("dataset_sha256") or ""),
    }
    if isinstance(zs_cmp.get("verdict"), str):
        conditions["zero_shot_verdict"] = zs_cmp["verdict"]
    if isinstance(zs_cmp.get("n_holdout_frames"), int):
        conditions["n_holdout_frames"] = zs_cmp["n_holdout_frames"]
    if isinstance(zs_cmp.get("f_rmse_diff_meV_per_A"), (int, float)):
        conditions["f_rmse_diff_meV_per_A"] = round(float(zs_cmp["f_rmse_diff_meV_per_A"]), 4)

    lineage: dict[str, Any] = {
        "node": POTENTIAL_FORCE_FIT_ERROR.name,
        "node_uid": node_id(POTENTIAL_FORCE_FIT_ERROR),
        "material": {"name": material},
        "conditions": conditions,
        "params": {},
    }
    rec_id = lineage_id(lineage)

    source = {
        "kind": "simulation",
        "ref": runner,
        "detail": (
            f"Held-out MLIP validation from {runner} nep_train "
            f"(mode={conditions['mode']}, zero_shot={conditions.get('zero_shot_verdict', 'n/a')})."
        ),
    }

    results: list[dict[str, Any]] = [
        {
            "variable": POTENTIAL_FORCE_FIT_ERROR.name,
            "material": material,
            "value": round(float(f_mev) / 1000.0, 6),
            "units": "eV/A",
            "conditions": conditions,
            "source": source,
            "artifact": "train/metrics.json",
        }
    ]
    if isinstance(e_mev, (int, float)):
        results.append(
            {
                "variable": POTENTIAL_ENERGY_FIT_ERROR.name,
                "material": material,
                "value": round(float(e_mev) / 1000.0, 6),
                "units": "eV/atom",
                "conditions": conditions,
                "source": source,
                "artifact": "train/metrics.json",
            }
        )
    if isinstance(v_mev, (int, float)):
        results.append(
            {
                "variable": POTENTIAL_VIRIAL_FIT_ERROR.name,
                "material": material,
                "value": round(float(v_mev) / 1000.0, 6),
                "units": "eV/atom",
                "conditions": conditions,
                "source": source,
                "artifact": "train/metrics.json",
            }
        )

    record: dict[str, Any] = {
        "id": rec_id,
        "lineage": lineage,
        "execution": {
            "code": code,
            "runner": runner,
        },
        "artifacts": [],
        "mirrors": {},
        "results": results,
    }
    errors = validate_record(record)
    if errors:
        raise ValueError(f"Generated MLIP validation record failed schema validation: {errors}")
    return record
