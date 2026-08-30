"""
Expected Value engine -- Decision layer.

Loads the trained per-action models (from ml/artifacts/) and computes:
    EV(action) = P(success | action, context) * amount - action_cost

Produces the full EV Table used by the demo, the policy engine (Phase 8),
and persisted into decisions.ev_table (JSONB).
"""

import json
from pathlib import Path

import joblib
import pandas as pd

# Costs must match simulator/bank_simulator.py exactly -- these are the
# real assumed operational costs the EV math uses, not simulator internals.
ACTION_COSTS = {
    "retry_now": 5.0,
    "retry_after_6h": 5.0,
    "retry_after_24h": 5.0,
    "notify_customer": 15.0,
    "escalate_human": 120.0,
}

ALL_ACTIONS = list(ACTION_COSTS.keys())

_ARTIFACTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "ml" / "artifacts"


class EVEngine:
    """
    Loads models once at construction (not per-call) -- this class is meant
    to be instantiated once (e.g. at app startup) and reused across requests.
    """

    def __init__(self, artifacts_dir: Path = _ARTIFACTS_DIR):
        self.artifacts_dir = artifacts_dir
        self.models: dict[str, object] = {}
        self.feature_columns: list[str] = []
        self._load_artifacts()

    def _load_artifacts(self) -> None:
        columns_path = self.artifacts_dir / "feature_columns.json"
        if not columns_path.exists():
            raise FileNotFoundError(
                f"feature_columns.json not found at {columns_path}. "
                "Run `python -m ml.train` from the project root first."
            )
        with columns_path.open() as f:
            self.feature_columns = json.load(f)

        for action in ALL_ACTIONS:
            model_path = self.artifacts_dir / f"model_{action}.joblib"
            if model_path.exists():
                self.models[action] = joblib.load(model_path)
            # actions with no trained model (insufficient data) are simply
            # absent from self.models -- handled explicitly in score_actions,
            # never silently defaulted to a guessed probability.

    def _build_single_row_features(self, context: dict) -> pd.DataFrame:
        """
        Builds a one-hot feature row for a SINGLE context dict, aligned to
        the fixed feature_columns from training. Any category value not
        seen during training simply produces all-zero dummy columns for
        that feature (a legitimate, explainable "unseen category" case).
        """
        row = pd.DataFrame([context])
        numeric_bool_cols = [
            "amount_inr", "attempt_number", "customer_prior_success_rate",
            "is_recurring", "e_mandate_afa_required", "bank_holiday",
        ]
        for col in ["is_recurring", "e_mandate_afa_required", "bank_holiday"]:
            row[col] = row[col].astype(int)

        categorical = pd.get_dummies(
            row[["method", "decline_code", "day_of_week"]],
            prefix=["method", "decline_code", "day_of_week"],
        )
        features = pd.concat([row[numeric_bool_cols], categorical], axis=1)
        return features.reindex(columns=self.feature_columns, fill_value=0)

    def score_actions(self, context: dict) -> dict[str, dict]:
        """
        Returns an EV table:
        {
          "retry_now": {"p_success": 0.61, "ev": 5182.3, "model_available": True},
          "escalate_human": {"p_success": None, "ev": None, "model_available": False},
          ...
        }
        `context` must contain: method, decline_code, day_of_week, amount_inr,
        attempt_number, customer_prior_success_rate, is_recurring,
        e_mandate_afa_required, bank_holiday.
        """
        X = self._build_single_row_features(context)
        amount = context["amount_inr"]
        ev_table = {}

        for action in ALL_ACTIONS:
            cost = ACTION_COSTS[action]
            model = self.models.get(action)

            if model is None:
                ev_table[action] = {
                    "p_success": None,
                    "ev": None,
                    "cost": cost,
                    "model_available": False,
                    "reason": "no trained model for this action (insufficient training data)",
                }
                continue

            p_success = float(model.predict_proba(X)[:, 1][0])
            ev = p_success * amount - cost

            ev_table[action] = {
                "p_success": round(p_success, 4),
                "ev": round(ev, 2),
                "cost": cost,
                "model_available": True,
            }

            
        return ev_table

    def rank_actions(self, context: dict) -> list[str]:
        """Returns action names ranked by EV descending. Actions with no
        model (ev=None) are ranked last, never treated as EV=0 or dropped
        silently -- the policy engine (Phase 8) needs to see them too."""
        ev_table = self.score_actions(context)
        return sorted(
            ev_table.keys(),
            key=lambda a: (ev_table[a]["ev"] is None, -(ev_table[a]["ev"] or 0)),
        )