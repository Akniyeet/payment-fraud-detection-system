"""Loads train and validation artifacts of PFD-24. There is deliberately no way to load test."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ALLOWED = ("train", "val")
CATEGORICAL = "merchant_category_code"


def load(version_dir: Path, split: str) -> tuple[pd.DataFrame, np.ndarray]:
    if split not in ALLOWED:
        raise ValueError(f"split {split!r} is locked until the final M3 experiments")
    expected = json.loads((version_dir / "manifest.json").read_text(encoding="utf-8"))["artifacts_sha256"]
    parts = {}
    for kind in ("features", "labels"):
        name = f"{kind}/{split}.parquet"
        raw = (version_dir / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected[name]:
            raise ValueError(f"{name} does not match manifest.json, rebuild the dataset")
        parts[kind] = pd.read_parquet(version_dir / name)
    x, y = parts["features"], parts["labels"]
    if not (x["transaction_id"].to_numpy() == y["transaction_id"].to_numpy()).all():
        raise ValueError("labels are not aligned with features")
    if "hour_of_day" not in x:
        raise ValueError("dataset was built with feature schema 1.0.0, rebuild it with data_pipeline")
    return x, y["is_fraud"].to_numpy()


def contract_features(version_dir: Path) -> tuple[list[str], str]:
    schema = yaml.safe_load((version_dir / "feature_schema.yaml").read_text(encoding="utf-8"))
    return [f["name"] for f in schema["features"]], schema["version"]


def encode(x: pd.DataFrame, features: list[str], categories: list[str]) -> np.ndarray:
    """Feature matrix in a fixed column order. MCC becomes its position in `categories`;
    an unknown MCC becomes NaN, which LightGBM treats as missing."""
    codes = {c: float(i) for i, c in enumerate(categories)}
    cols = [x[f].map(codes) if f == CATEGORICAL else x[f] for f in features]
    return np.column_stack([np.asarray(c, dtype="float64") for c in cols])


def time_cut(x: pd.DataFrame, last_share: float) -> np.ndarray:
    """True for the older part. Equal timestamps stay together."""
    ts = x["timestamp"].to_numpy()  # ISO strings with fixed width sort like dates
    return ts < ts[int(len(ts) * (1 - last_share))]
