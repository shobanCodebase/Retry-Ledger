"""
GET /metrics/comparison -- serves the LOCKED Phase 12 artifacts as-is.
Never recomputes IPS/DR. Never modifies the values on disk.
"""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter()

_ARTIFACTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "ml" / "artifacts"


@router.get("/metrics/comparison")
def metrics_comparison():
    model_quality_path = _ARTIFACTS_DIR / "train_metrics.json"
    policy_value_path = _ARTIFACTS_DIR / "offline_eval.json"

    if not model_quality_path.exists() or not policy_value_path.exists():
        raise HTTPException(
            status_code=503,
            detail="Evaluation artifacts not found. Run `python -m ml.train` and "
                   "`python -m ml.evaluate_offline` from the project root first.",
        )

    with model_quality_path.open() as f:
        model_quality = json.load(f)
    with policy_value_path.open() as f:
        policy_value = json.load(f)

    return {
        "model_quality": model_quality,  # AUROC/PR-AUC/Brier per action, incl. retry_after_24h limitation note
        "policy_value": policy_value,    # IPS/DR/bootstrap CI/baseline comparison, incl. SIMULATED disclaimer
    }