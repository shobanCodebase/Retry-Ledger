"""
Feature engineering for the outcome models.

CRITICAL: only OBSERVABLE fields from the logged dataset are used here.
true_cause (simulator-only, in the _hidden.csv file) must NEVER be
imported by this module or anything downstream of it.
"""

import pandas as pd

CATEGORICAL_FEATURES = ["method", "decline_code", "day_of_week"]
NUMERIC_FEATURES = [
    "amount_inr",
    "attempt_number",
    "customer_prior_success_rate",
]
BOOLEAN_FEATURES = ["is_recurring", "e_mandate_afa_required", "bank_holiday"]

ALL_ACTIONS = ["retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"]


def load_dataset(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    # basic type coercion -- CSV round-trips booleans as strings
    for col in BOOLEAN_FEATURES:
        df[col] = df[col].astype(str).str.lower().map({"true": True, "false": False})
    df["reward_positive"] = df["observed_outcome"] == "recovered"
    return df


def build_feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns a one-hot-encoded feature matrix. Deliberately simple
    (pd.get_dummies, not a fitted sklearn ColumnTransformer/pipeline)
    for Phase 6 -- revisit only if train/inference skew becomes a
    real problem once the orchestrator (Phase 9) needs single-row
    inference with a consistent column set.
    """
    features = df[NUMERIC_FEATURES + BOOLEAN_FEATURES].copy()
    for col in BOOLEAN_FEATURES:
        features[col] = features[col].astype(int)

    categorical = pd.get_dummies(df[CATEGORICAL_FEATURES], prefix=CATEGORICAL_FEATURES)
    return pd.concat([features, categorical], axis=1)


def split_by_action(df: pd.DataFrame, action: str) -> pd.DataFrame:
    """Returns only the logged rows where this action was actually taken --
    required because we're training one binary model per action on the
    LOGGED bandit data (not full counterfactual data), per the approved
    off-policy evaluation design."""
    return df[df["logged_action"] == action].reset_index(drop=True)