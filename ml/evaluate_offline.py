"""
Offline policy evaluation -- IPS and Doubly Robust estimators.

Evaluates what Retry Ledger's policy WOULD have earned, using only the
LOGGED bandit data (action actually taken + its known propensity) --
never re-running the simulator live. This is what makes the comparison
scientifically valid rather than circular.

All monetary outputs from this module are SIMULATED estimates under
the documented BankSimulator and must never be presented as real
production revenue.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import mlflow

from ml.features import ALL_ACTIONS, build_feature_matrix, load_dataset


ACTION_COSTS = {
    "retry_now": 5.0,
    "retry_after_6h": 5.0,
    "retry_after_24h": 5.0,
    "notify_customer": 15.0,
    "escalate_human": 120.0,
}

MIN_VALID_PROPENSITY = 1e-6  # propensities below this are treated as invalid/unusable


def load_models(artifacts_dir: Path) -> tuple[dict, list[str]]:
    import joblib
    with (artifacts_dir / "feature_columns.json").open() as f:
        feature_columns = json.load(f)
    models = {}
    for action in ALL_ACTIONS:
        path = artifacts_dir / f"model_{action}.joblib"
        if path.exists():
            models[action] = joblib.load(path)
    return models, feature_columns


def retry_ledger_action_probs(df: pd.DataFrame, models: dict, feature_columns: list[str]) -> pd.DataFrame:
    """
    For each row, computes Retry Ledger's own action probabilities as a
    SOFT policy: probability mass proportional to each action's modeled
    EV among actions with a trained model (EV floored at 0 before
    normalizing, so a negative-EV action gets ~0 weight rather than a
    negative "probability"). A soft (not one-hot/deterministic) policy
    is required for IPS/DR math to be well-defined; a deterministic
    policy is the limit as this softness -> 0, which we approximate
    honestly rather than pretending to implement separately.
    """
    X = build_feature_matrix(df).reindex(columns=feature_columns, fill_value=0)
    amounts = df["amount_inr"].values

    action_probs = {}
    for action in ALL_ACTIONS:
        model = models.get(action)
        if model is None:
            action_probs[action] = np.zeros(len(df))
            continue
        p_success = model.predict_proba(X)[:, 1]
        ev = p_success * amounts - ACTION_COSTS[action]
        action_probs[action] = np.clip(ev, a_min=0, a_max=None)

    ev_matrix = np.column_stack([action_probs[a] for a in ALL_ACTIONS])
    row_sums = ev_matrix.sum(axis=1, keepdims=True)
    # rows where every action has EV<=0 (all clipped to 0): fall back to
    # uniform probability rather than dividing by zero
    safe_sums = np.where(row_sums == 0, 1.0, row_sums)
    probs = np.where(row_sums == 0, 1.0 / len(ALL_ACTIONS), ev_matrix / safe_sums)

    return pd.DataFrame(probs, columns=ALL_ACTIONS, index=df.index)


def fixed_schedule_baseline_probs(df: pd.DataFrame) -> pd.DataFrame:
    """Deterministic baseline: always retry_after_6h. Represented as a
    one-hot probability table for a uniform IPS/DR interface with the
    Retry Ledger soft policy above."""
    probs = pd.DataFrame(0.0, index=df.index, columns=ALL_ACTIONS)
    probs["retry_after_6h"] = 1.0
    return probs


def compute_ips(df: pd.DataFrame, target_action_probs: pd.DataFrame) -> np.ndarray:
    """
    Per-row IPS estimate: (target_policy_prob_of_logged_action / logging_propensity) * reward.
    Rows with invalid (missing, zero, or negative) logging propensity are
    EXCLUDED, not treated as zero-weight -- a zero/negative propensity is
    a data-quality problem, not a legitimate signal, and silently zero-
    weighting it would hide the issue rather than surface it.
    """
    logged_actions = df["logged_action"].values
    propensities = df["action_propensity"].values
    rewards = df["reward"].values

    valid_mask = np.isfinite(propensities) & (propensities >= MIN_VALID_PROPENSITY)

    target_probs_for_logged_action = np.array([
        target_action_probs.iloc[i][logged_actions[i]] for i in range(len(df))
    ])

    ips_values = np.full(len(df), np.nan)
    ips_values[valid_mask] = (
        target_probs_for_logged_action[valid_mask] / propensities[valid_mask]
    ) * rewards[valid_mask]

    return ips_values, valid_mask


def compute_doubly_robust(
    df: pd.DataFrame, target_action_probs: pd.DataFrame, models: dict, feature_columns: list[str]
) -> tuple[np.ndarray, np.ndarray]:
    """
    Doubly Robust estimator: combines the IPS correction with a direct-method
    (model-based) value estimate, so the result stays consistent even if
    EITHER the propensity model OR the outcome model is imperfect (hence
    "doubly robust" -- correct if at least one of the two is right).

    DR = V_hat(x) + (propensity_weight) * (reward - Q_hat(x, logged_action))

    where V_hat(x) = sum_a target_prob(a|x) * Q_hat(x, a)   [direct method value]
          Q_hat(x, a) = model's predicted p_success(a|x) * amount - cost(a)  [modeled value of action a]
    """
    X = build_feature_matrix(df).reindex(columns=feature_columns, fill_value=0)
    amounts = df["amount_inr"].values
    logged_actions = df["logged_action"].values
    propensities = df["action_propensity"].values
    rewards = df["reward"].values

    # Q_hat(x, a) for every action -- modeled expected value per action per row
    q_hat = {}
    for action in ALL_ACTIONS:
        model = models.get(action)
        if model is None:
            q_hat[action] = np.zeros(len(df))
            continue
        p_success = model.predict_proba(X)[:, 1]
        q_hat[action] = p_success * amounts - ACTION_COSTS[action]

    q_hat_matrix = np.column_stack([q_hat[a] for a in ALL_ACTIONS])
    target_probs_matrix = target_action_probs[ALL_ACTIONS].values
    v_hat = (target_probs_matrix * q_hat_matrix).sum(axis=1)  # direct-method value estimate

    q_hat_logged = np.array([q_hat[logged_actions[i]][i] for i in range(len(df))])
    target_probs_for_logged_action = np.array([
        target_action_probs.iloc[i][logged_actions[i]] for i in range(len(df))
    ])

    valid_mask = np.isfinite(propensities) & (propensities >= MIN_VALID_PROPENSITY)

    dr_values = np.full(len(df), np.nan)
    dr_values[valid_mask] = v_hat[valid_mask] + (
        target_probs_for_logged_action[valid_mask] / propensities[valid_mask]
    ) * (rewards[valid_mask] - q_hat_logged[valid_mask])

    return dr_values, valid_mask


def bootstrap_ci(values: np.ndarray, seed: int, n_bootstrap: int = 2000, ci: float = 0.95) -> dict:
    """Reproducible bootstrap CI over a 1D array of per-row estimator values."""
    rng = np.random.default_rng(seed)
    n = len(values)
    means = np.empty(n_bootstrap)
    for i in range(n_bootstrap):
        sample = rng.choice(values, size=n, replace=True)
        means[i] = sample.mean()

    alpha = 1 - ci
    lower = float(np.percentile(means, 100 * alpha / 2))
    upper = float(np.percentile(means, 100 * (1 - alpha / 2)))
    return {"mean": float(values.mean()), "ci_lower": lower, "ci_upper": upper, "n_bootstrap": n_bootstrap}


def run_evaluation(splits_dir: str, artifacts_dir: str, seed: int) -> dict:
    test_df = load_dataset(f"{splits_dir}/test.csv")
    models, feature_columns = load_models(Path(artifacts_dir))

    rl_probs = retry_ledger_action_probs(test_df, models, feature_columns)
    baseline_probs = fixed_schedule_baseline_probs(test_df)

    rl_ips, rl_ips_mask = compute_ips(test_df, rl_probs)
    baseline_ips, baseline_ips_mask = compute_ips(test_df, baseline_probs)

    rl_dr, rl_dr_mask = compute_doubly_robust(test_df, rl_probs, models, feature_columns)
    baseline_dr, baseline_dr_mask = compute_doubly_robust(test_df, baseline_probs, models, feature_columns)

    results = {
        "note": "All figures are SIMULATED estimates under the documented BankSimulator and do not represent real production revenue.",
        "n_test_rows": len(test_df),
        "retry_ledger": {
            "ips": bootstrap_ci(rl_ips[rl_ips_mask], seed=seed),
            "dr": bootstrap_ci(rl_dr[rl_dr_mask], seed=seed),
            "n_valid_propensity_rows": int(rl_ips_mask.sum()),
        },
        "fixed_schedule_baseline": {
            "ips": bootstrap_ci(baseline_ips[baseline_ips_mask], seed=seed),
            "dr": bootstrap_ci(baseline_dr[baseline_dr_mask], seed=seed),
            "n_valid_propensity_rows": int(baseline_ips_mask.sum()),
        },
    }
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits-dir", type=str, default="data/splits")
    parser.add_argument("--artifacts-dir", type=str, default="ml/artifacts")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=str, default="ml/artifacts/offline_eval.json")
    args = parser.parse_args()

    results = run_evaluation(args.splits_dir, args.artifacts_dir, args.seed)

    with open(args.out, "w") as f:
        json.dump(results, f, indent=2)
        mlflow.set_tracking_uri(f"file:{Path('mlruns').resolve()}")
    mlflow.set_experiment("retry-ledger-policy-value")
    with mlflow.start_run(run_name=f"offline_eval_seed{args.seed}"):
        mlflow.log_param("seed", args.seed)
        mlflow.log_param("n_test_rows", results["n_test_rows"])
        for policy_key in ("retry_ledger", "fixed_schedule_baseline"):
            for estimator in ("ips", "dr"):
                entry = results[policy_key][estimator]
                prefix = f"{policy_key}_{estimator}"
                mlflow.log_metric(f"{prefix}_mean", entry["mean"])
                mlflow.log_metric(f"{prefix}_ci_lower", entry["ci_lower"])
                mlflow.log_metric(f"{prefix}_ci_upper", entry["ci_upper"])
        mlflow.log_artifact(args.out)
        print(f"\nMLflow run logged: {mlflow.active_run().info.run_id}")

    print(json.dumps(results, indent=2))
    print(f"\nWritten to {args.out}")


if __name__ == "__main__":
    main()