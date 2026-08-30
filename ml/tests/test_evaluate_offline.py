import numpy as np
import pandas as pd
import pytest
from unittest.mock import MagicMock
import pandas as pd

from ml.evaluate_offline import compute_ips, bootstrap_ci, MIN_VALID_PROPENSITY
from ml.evaluate_offline import compute_doubly_robust, run_evaluation
from ml.evaluate_offline import run_evaluation


def test_ips_hand_calculation():
    """Hand-verified IPS: 2 rows, target policy puts prob 1.0 on the
    logged action for row 0 and 0.5 for row 1 -- IPS = (target_prob/propensity)*reward."""
    df = pd.DataFrame({
        "logged_action": ["retry_now", "retry_now"],
        "action_propensity": [0.5, 0.25],
        "reward": [100.0, 200.0],
    })
    target_probs = pd.DataFrame({"retry_now": [1.0, 0.5], "escalate_human": [0.0, 0.5]})

    ips_values, mask = compute_ips(df, target_probs)

    expected_row0 = (1.0 / 0.5) * 100.0  # = 200.0
    expected_row1 = (0.5 / 0.25) * 200.0  # = 400.0

    assert mask.all()
    assert ips_values[0] == pytest.approx(expected_row0)
    assert ips_values[1] == pytest.approx(expected_row1)


def test_ips_excludes_invalid_propensity_rows():
    df = pd.DataFrame({
        "logged_action": ["retry_now", "retry_now", "retry_now"],
        "action_propensity": [0.5, 0.0, np.nan],
        "reward": [100.0, 200.0, 300.0],
    })
    target_probs = pd.DataFrame({"retry_now": [1.0, 1.0, 1.0]})

    ips_values, mask = compute_ips(df, target_probs)

    assert mask.tolist() == [True, False, False]
    assert not np.isnan(ips_values[0])
    assert np.isnan(ips_values[1])
    assert np.isnan(ips_values[2])


def test_bootstrap_ci_is_reproducible_with_same_seed():
    values = np.array([100.0, 200.0, -50.0, 300.0, 150.0])
    result1 = bootstrap_ci(values, seed=7, n_bootstrap=500)
    result2 = bootstrap_ci(values, seed=7, n_bootstrap=500)
    assert result1 == result2


def test_bootstrap_ci_different_seeds_can_differ():
    values = np.array([100.0, 200.0, -50.0, 300.0, 150.0])
    result1 = bootstrap_ci(values, seed=1, n_bootstrap=500)
    result2 = bootstrap_ci(values, seed=2, n_bootstrap=500)
    # means should be very close (same data), CIs may differ slightly due
    # to resampling randomness -- just confirm the function runs and mean is stable
    assert result1["mean"] == result2["mean"]


def test_bootstrap_ci_lower_bound_below_upper_bound():
    values = np.array([10.0, 20.0, 30.0, 40.0, 50.0])
    result = bootstrap_ci(values, seed=42, n_bootstrap=1000)
    assert result["ci_lower"] <= result["mean"] <= result["ci_upper"]


def test_dr_hand_calculation():
    """
    Hand-verified DR for a single action's model, single row.
    Q_hat(x, retry_now) = p_success * amount - cost = 0.5*1000 - 5 = 495.0
    All other actions have no model -> q_hat defaults to 0, and target_probs
    gives them 0 weight, so they don't affect V_hat.
    V_hat = 1.0*495.0 + 0*0 + 0*0 + 0*0 + 0*0 = 495.0
    logged_action = retry_now, propensity=0.5, reward=600.0
    DR = V_hat + (target_prob_for_logged/propensity) * (reward - Q_hat_logged)
       = 495.0 + (1.0/0.5) * (600.0 - 495.0)
       = 495.0 + 2*105.0 = 705.0
    """
    df = pd.DataFrame({
        "amount_inr": [1000.0],
        "logged_action": ["retry_now"],
        "action_propensity": [0.5],
        "reward": [600.0],
        "method": ["upi"], "decline_code": ["TEMP_RISK"], "day_of_week": ["Friday"],
        "attempt_number": [1], "customer_prior_success_rate": [0.9],
        "is_recurring": [False], "e_mandate_afa_required": [False], "bank_holiday": [False],
    })
    target_probs = pd.DataFrame({
        "retry_now": [1.0], "retry_after_6h": [0.0], "retry_after_24h": [0.0],
        "notify_customer": [0.0], "escalate_human": [0.0],
    })

    mock_model = MagicMock()
    mock_model.predict_proba.return_value = np.array([[0.5, 0.5]])  # p_success = 0.5

    models = {"retry_now": mock_model}
    feature_columns = ["amount_inr", "attempt_number", "customer_prior_success_rate",
                        "is_recurring", "e_mandate_afa_required", "bank_holiday"]

    dr_values, mask = compute_doubly_robust(df, target_probs, models, feature_columns)

    assert mask[0]
    assert dr_values[0] == pytest.approx(705.0, abs=0.01)

def test_run_evaluation_produces_expected_structure():
    """Integration test against the REAL trained artifacts and REAL test
    split -- confirms the full pipeline runs end-to-end and produces the
    documented output shape. Does not assert specific numeric outcomes
    (those depend on trained model state and are covered by the hand-
    calculation tests above for correctness of the FORMULA)."""
    results = run_evaluation(splits_dir="data/splits", artifacts_dir="ml/artifacts", seed=42)

    assert "note" in results
    assert "SIMULATED" in results["note"]
    assert "retry_ledger" in results
    assert "fixed_schedule_baseline" in results

    for policy_key in ("retry_ledger", "fixed_schedule_baseline"):
        for estimator in ("ips", "dr"):
            entry = results[policy_key][estimator]
            assert "mean" in entry
            assert "ci_lower" in entry
            assert "ci_upper" in entry
            assert entry["ci_lower"] <= entry["mean"] <= entry["ci_upper"]