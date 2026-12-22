"""Chronological split. Nothing is shuffled."""
import numpy as np
import pandas as pd

SPLITS = ("train", "val", "test")


def temporal_split(ts_ms: pd.Series, ratios: dict) -> pd.Series:
    """`ts_ms` must be sorted. Cuts are made on time values, not on row numbers, so transactions
    with the same timestamp always stay in the same split and the boundaries are strict."""
    if abs(sum(ratios[s] for s in SPLITS) - 1) > 1e-9:
        raise ValueError("split ratios must sum to 1")
    if not ts_ms.is_monotonic_increasing:
        raise ValueError("transactions are not sorted by time")
    ts, n = ts_ms.to_numpy(), len(ts_ms)
    val_from = ts[min(round(n * ratios["train"]), n - 1)]
    test_from = ts[min(round(n * (ratios["train"] + ratios["val"])), n - 1)]
    out = pd.Series(np.select([ts < val_from, ts < test_from], ["train", "val"], "test"), index=ts_ms.index)
    empty = set(SPLITS) - set(out.unique())
    if empty:
        raise ValueError(f"empty split(s) {sorted(empty)}: too few distinct timestamps")
    return out
