import pytest

from app.decision.ev_engine import EVEngine, ACTION_COSTS, ALL_ACTIONS


@pytest.fixture(scope="module")
def engine():
    return EVEngine()


@pytest.fixture
def sample_context():
    return {
        "method": "upi", "decline_code": "TEMP_RISK", "day_of_week": "Friday",
        "amount_inr": 8499.0, "attempt_number": 1,
        "customer_prior_success_rate": 0.92, "is_recurring": False,
        "e_mandate_afa_required": False, "bank_holiday": False,
    }


def test_score_actions_returns_all_five_actions(engine, sample_context):
    ev_table = engine.score_actions(sample_context)
    assert set(ev_table.keys()) == set(ALL_ACTIONS)


def test_ev_formula_matches_hand_calculation(engine, sample_context):
    """Hand-verify EV = p_success * amount - cost for one action, using
    the model's own reported (rounded) p_success. Uses a small tolerance
    since ev_table's p_success is rounded to 4dp for display/storage,
    while the internally-computed ev uses full precision -- a few paisa
    of difference here is expected rounding behavior, not a bug."""
    ev_table = engine.score_actions(sample_context)
    action = "retry_now"
    p = ev_table[action]["p_success"]
    expected_ev = p * sample_context["amount_inr"] - ACTION_COSTS[action]
    assert abs(ev_table[action]["ev"] - expected_ev) < 1.0  # within ~1 rupee, rounding tolerance

def test_all_probabilities_in_valid_range(engine, sample_context):
    ev_table = engine.score_actions(sample_context)
    for action, result in ev_table.items():
        if result["model_available"]:
            assert 0.0 <= result["p_success"] <= 1.0


def test_rank_actions_returns_all_actions_in_ev_descending_order(engine, sample_context):
    ranked = engine.rank_actions(sample_context)
    ev_table = engine.score_actions(sample_context)

    assert set(ranked) == set(ALL_ACTIONS)

    ev_values = [ev_table[a]["ev"] for a in ranked if ev_table[a]["ev"] is not None]
    assert ev_values == sorted(ev_values, reverse=True)


def test_unseen_category_value_does_not_crash(engine):
    """A method/decline_code never seen in training should produce
    all-zero dummy columns, not an error -- this is the real-world
    'new decline code shows up in production' scenario."""
    context = {
        "method": "wallet",  # not in training data
        "decline_code": "SOME_NEW_CODE",  # not in training data
        "day_of_week": "Monday",
        "amount_inr": 1000.0, "attempt_number": 1,
        "customer_prior_success_rate": 0.5, "is_recurring": False,
        "e_mandate_afa_required": False, "bank_holiday": False,
    }
    ev_table = engine.score_actions(context)
    assert set(ev_table.keys()) == set(ALL_ACTIONS)


def test_higher_cost_action_penalized_relative_to_equal_probability():
    """Direct formula test, independent of any trained model --
    confirms escalate_human's ev is always cost-penalized correctly."""
    p = 0.5
    amount = 10000.0
    ev_cheap = p * amount - ACTION_COSTS["retry_now"]
    ev_expensive = p * amount - ACTION_COSTS["escalate_human"]
    assert ev_cheap > ev_expensive

def test_ev_table_cost_matches_action_costs_constant(engine, sample_context):
    ev_table = engine.score_actions(sample_context)
    for action, result in ev_table.items():
        assert result["cost"] == ACTION_COSTS[action]