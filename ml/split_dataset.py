"""
Creates reproducible train/val/test splits from the raw logged dataset.
Writes to data/splits/ so downstream training/eval always reads
from a fixed, versioned split rather than re-splitting randomly each run.
"""

import argparse

import numpy as np
import pandas as pd

from ml.features import load_dataset


def split(seed: int, raw_path: str, out_dir: str, train_frac: float = 0.7, val_frac: float = 0.15):
    df = load_dataset(raw_path)
    rng = np.random.default_rng(seed)

    shuffled_idx = rng.permutation(len(df))
    n_train = int(len(df) * train_frac)
    n_val = int(len(df) * val_frac)

    train_idx = shuffled_idx[:n_train]
    val_idx = shuffled_idx[n_train:n_train + n_val]
    test_idx = shuffled_idx[n_train + n_val:]

    df.iloc[train_idx].to_csv(f"{out_dir}/train.csv", index=False)
    df.iloc[val_idx].to_csv(f"{out_dir}/val.csv", index=False)
    df.iloc[test_idx].to_csv(f"{out_dir}/test.csv", index=False)

    print(f"train={len(train_idx)}, val={len(val_idx)}, test={len(test_idx)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--raw", type=str, default="data/raw/payment_failures_seed42.csv")
    parser.add_argument("--out", type=str, default="data/splits")
    args = parser.parse_args()
    split(seed=args.seed, raw_path=args.raw, out_dir=args.out)


if __name__ == "__main__":
    main()