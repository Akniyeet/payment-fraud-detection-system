import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def fake_sparkov(raw_dir: Path, n: int, cards: int, seed: int = 0) -> None:
    """Random data with the real Sparkov column names. Not useful for model quality."""
    r = np.random.default_rng(seed)
    # whole minutes on purpose: many equal timestamps, the hard case for boundaries
    t = pd.Timestamp("2019-01-01") + pd.to_timedelta(np.sort(r.integers(0, 730 * 1440, n)), unit="min")
    cats = ["entertainment", "food_dining", "gas_transport", "grocery_pos", "misc_net", "shopping_net", "travel"]
    df = pd.DataFrame({
        "trans_date_trans_time": t.strftime("%Y-%m-%d %H:%M:%S"),
        "cc_num": 4_000_000_000_000_000 + r.integers(0, cards, n),
        "merchant": [f"fraud_M{i}" for i in r.integers(0, 700, n)],
        "category": r.choice(cats, n), "amt": (r.lognormal(3.5, 1.2, n) + 1).round(2),
        "first": "Jane", "last": "Doe", "dob": "1990-01-01",
        "trans_num": [f"{i:032x}" for i in range(n)],
        "unix_time": 0, "merch_lat": r.uniform(30, 48, n), "merch_long": r.uniform(-120, -70, n),
        "is_fraud": (r.random(n) < 0.006).astype(int),
    })
    raw_dir.mkdir(parents=True, exist_ok=True)
    cut = int(n * 0.7)
    df[:cut].to_csv(raw_dir / "fraudTrain.csv")
    df[cut:].to_csv(raw_dir / "fraudTest.csv")


@pytest.fixture
def sparkov_raw(tmp_path):
    fake_sparkov(tmp_path / "raw", n=6000, cards=25)
    return tmp_path / "raw"
