import csv
from pathlib import Path

from simulator.generate_dataset import generate


def test_generate_is_reproducible(tmp_path):
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"

    generate(seed=7, n=50, out_dir=out1)
    generate(seed=7, n=50, out_dir=out2)

    file1 = (out1 / "payment_failures_seed7.csv").read_text()
    file2 = (out2 / "payment_failures_seed7.csv").read_text()

    assert file1 == file2


def test_generate_produces_expected_row_count_and_columns():
    out = Path("simulator/tests/_tmp_out")
    generate(seed=99, n=20, out_dir=out)

    with (out / "payment_failures_seed99.csv").open() as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 20
    assert set(rows[0].keys()) == {
        "payment_id", "merchant_id", "method", "amount_inr", "attempt_number",
        "decline_code", "decline_raw_message", "is_recurring",
        "e_mandate_afa_required", "timestamp", "day_of_week", "bank_holiday",
        "customer_prior_success_rate", "logged_action", "action_propensity",
        "observed_outcome", "reward",
    }
    assert rows[0]["logged_action"] in {
        "retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"
    }

    # cleanup
    for f in out.iterdir():
        f.unlink()
    out.rmdir()