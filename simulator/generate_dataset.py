"""
generate_dataset.py

Produces the logged bandit dataset used for training and off-policy
evaluation, plus a SEPARATE simulator-only file containing the hidden
true_cause for each row (never joined into the training data).

Usage:
    python -m simulator.generate_dataset --seed 42 --n 800
"""

import argparse
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from simulator.bank_simulator import ACTIONS, CAUSE_CATEGORIES, BankSimulator, SimulatedContext
from simulator.logging_policy import LoggingPolicy

METHODS = ["upi", "card", "netbanking", "emandate"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# Fixed reference point so timestamps are fully reproducible across runs —
# NOT datetime.now(), which would break determinism between identical-seed runs.
_REFERENCE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)

OBSERVABLE_FIELDS = [
    "payment_id", "merchant_id", "method", "amount_inr", "attempt_number",
    "decline_code", "decline_raw_message", "is_recurring",
    "e_mandate_afa_required", "timestamp", "day_of_week", "bank_holiday",
    "customer_prior_success_rate", "logged_action", "action_propensity",
    "observed_outcome", "reward",
]

SIMULATOR_ONLY_FIELDS = ["payment_id", "true_cause"]


def sample_context(rng: np.random.Generator, py_random: random.Random, payment_id: str) -> tuple[SimulatedContext, dict]:
    method = py_random.choice(METHODS)
    true_cause = py_random.choice(CAUSE_CATEGORIES)
    amount = round(float(rng.uniform(150, 60000)), 2)
    attempt_number = int(rng.integers(1, 4))
    is_recurring = method == "emandate" or py_random.random() < 0.2
    afa_required = method == "emandate" and py_random.random() < 0.6
    day_of_week = py_random.choice(DAYS)
    bank_holiday = py_random.random() < 0.08
    prior_success = round(float(np.clip(rng.normal(0.6, 0.2), 0.0, 1.0)), 4)

    decline_code_map = {
        "temporary_risk_decline": "TEMP_RISK",
        "insufficient_funds": "INSUFF_FUNDS",
        "bank_decline": "BANK_DECLINE",
        "expired_card": "CARD_EXPIRED",
        "afa_required": "AFA_REQUIRED",
        "bank_timeout": "BANK_TIMEOUT",
    }
    decline_code = decline_code_map[true_cause]

    ctx = SimulatedContext(
        method=method,
        true_cause=true_cause,
        amount_inr=amount,
        customer_prior_success_rate=prior_success,
        attempt_number=attempt_number,
        bank_holiday=bank_holiday,
    )

    observable_row = {
        "payment_id": payment_id,
        "merchant_id": f"merchant_{int(rng.integers(1, 40)):03d}",
        "method": method,
        "amount_inr": amount,
        "attempt_number": attempt_number,
        "decline_code": decline_code,
        "decline_raw_message": f"{decline_code.lower()} on {method}",
        "is_recurring": is_recurring,
        "e_mandate_afa_required": afa_required,
        "timestamp": (_REFERENCE_TIME - timedelta(days=int(rng.integers(0, 30)), seconds=int(rng.integers(0, 86400)))).isoformat(),
        "day_of_week": day_of_week,
        "bank_holiday": bank_holiday,
        "customer_prior_success_rate": prior_success,
    }

    return ctx, observable_row


def generate(seed: int, n: int, out_dir: Path) -> None:
    rng = np.random.default_rng(seed)
    py_random = random.Random(seed)

    simulator = BankSimulator(rng)
    logging_policy = LoggingPolicy(rng, epsilon=0.3)

    out_dir.mkdir(parents=True, exist_ok=True)
    observable_path = out_dir / f"payment_failures_seed{seed}.csv"
    hidden_path = out_dir / f"payment_failures_seed{seed}_hidden.csv"

    with observable_path.open("w", newline="", encoding="utf-8") as obs_f, \
         hidden_path.open("w", newline="", encoding="utf-8") as hidden_f:

        obs_writer = csv.DictWriter(obs_f, fieldnames=OBSERVABLE_FIELDS)
        obs_writer.writeheader()
        hidden_writer = csv.DictWriter(hidden_f, fieldnames=SIMULATOR_ONLY_FIELDS)
        hidden_writer.writeheader()

        for i in range(n):
            payment_id = f"pay_sim_{seed}_{i:05d}"
            ctx, observable_row = sample_context(rng, py_random, payment_id)

            action, propensity = logging_policy.sample_action()
            observed_outcome, reward = simulator.resolve_outcome(ctx, action)

            observable_row["logged_action"] = action
            observable_row["action_propensity"] = propensity
            observable_row["observed_outcome"] = observed_outcome
            observable_row["reward"] = reward
            obs_writer.writerow(observable_row)

            hidden_writer.writerow({"payment_id": payment_id, "true_cause": ctx.true_cause})

    print(f"Wrote {n} rows to {observable_path}")
    print(f"Wrote {n} hidden rows to {hidden_path} (SIMULATOR-ONLY -- do not use for training)")


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic Retry Ledger payment-failure dataset.")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--n", type=int, default=800)
    parser.add_argument("--out", type=str, default="data/raw")
    args = parser.parse_args()

    generate(seed=args.seed, n=args.n, out_dir=Path(args.out))


if __name__ == "__main__":
    main()