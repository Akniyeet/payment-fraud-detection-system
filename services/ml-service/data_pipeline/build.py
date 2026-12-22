"""Raw CSV -> versioned train/val/test artifacts."""
import gzip
import hashlib
import json
import platform
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow
import yaml

from .adapters import LOADERS, clean, hash_card
from .features import RedisReference, compute_features, feature_names
from .split import SPLITS, temporal_split

PIPELINE_VERSION = "1.1.0"  # bump when code changes the output
SCHEMA_PATH = Path(__file__).parent / "config" / "feature_schema.yaml"
META = ["transaction_id", "card_token", "timestamp"]
PAYLOAD = ["transaction_id", "card_token", "amount", "currency", "timestamp", "merchant_id",
           "merchant_category_code", "geo_lat", "geo_lon"]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def iso(ts_ms: pd.Series) -> pd.Series:
    return pd.to_datetime(ts_ms, unit="ms", utc=True).dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str[:-3] + "Z"


def write_jsonl_gz(df: pd.DataFrame, path: Path) -> None:
    """Missing fields are omitted. mtime=0 keeps the file byte-identical between runs."""
    with open(path, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0, compresslevel=6) as gz:
        cols = [c for c in df.columns if df[c].notna().any()]
        for start in range(0, len(df), 100_000):
            for row in df[cols].iloc[start:start + 100_000].to_dict("records"):
                row = {k: v for k, v in row.items() if not pd.isna(v)}
                gz.write(json.dumps(row, separators=(",", ":")).encode() + b"\n")


def parity_sample(df: pd.DataFrame, size: int, min_cards: int) -> pd.DataFrame:
    """First transactions of several busy cards, interleaved in replay order.

    The Go parity test replays this against an empty Redis, so every card must start from its
    very first transaction. Several cards are needed to catch state mixed between cards.
    """
    per_card = -(-size // min_cards)  # rounded up
    counts = df.groupby("card_token").size().sort_values(ascending=False, kind="stable")
    enough = int(np.searchsorted(counts.clip(upper=per_card).cumsum(), size)) + 1
    chosen = df[df["card_token"].isin(counts.index[:max(enough, min_cards)])]
    return chosen.groupby("card_token").head(per_card).head(size)


def build(config_path: Path, raw_dir: Path, out_dir: Path, salt: str) -> Path:
    if len(salt) < 16:
        raise ValueError("CARD_TOKEN_SALT must be at least 16 characters")
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    schema = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
    inputs = {f: sha256_file(raw_dir / f) for f in cfg["inputs"]}
    identity = json.dumps([PIPELINE_VERSION, cfg, schema, inputs, hash_card("version-probe", salt)], sort_keys=True)
    version = hashlib.sha256(identity.encode()).hexdigest()[:12]

    df, cleaning = clean(LOADERS[cfg["dataset"]](raw_dir, cfg, salt))
    df["timestamp"] = iso(df["ts_ms"])
    split = temporal_split(df["ts_ms"], cfg["split"])
    # Computed on the full timeline: validation and test cards keep their past history,
    # as in production. Windows look only backwards, so this does not leak the future.
    feats = compute_features(df, schema)

    offline = [c for c in df.columns if c.startswith("offline_")]
    extra = df[offline]
    medians = {}
    if offline and cfg.get("offline_only_impute", "keep") == "median":
        numeric = extra.select_dtypes("number").columns
        medians = extra.loc[split == "train", numeric].median().fillna(0.0).to_dict()
        extra = extra.fillna(medians)
        text = [c for c in offline if c not in medians]
        extra = extra.astype({c: "object" for c in text}).fillna({c: "unknown" for c in text})

    final = out_dir / cfg["dataset"] / version
    tmp = final.with_name(version + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    for sub in ("features", "labels", "replay"):
        (tmp / sub).mkdir(parents=True)

    table = pd.concat([df[META], feats, extra], axis=1)
    stats = {}
    for name in SPLITS:
        m = split == name
        table[m].to_parquet(tmp / "features" / f"{name}.parquet", index=False)
        df.loc[m, ["transaction_id", "is_fraud"]].to_parquet(tmp / "labels" / f"{name}.parquet", index=False)
        write_jsonl_gz(df.loc[m, PAYLOAD], tmp / "replay" / f"{name}.jsonl.gz")
        stats[name] = {
            "rows": int(m.sum()), "share": round(float(m.mean()), 4),
            "fraud_rows": int(df.loc[m, "is_fraud"].sum()),
            "fraud_rate": round(float(df.loc[m, "is_fraud"].mean()), 6),
            "cards": int(df.loc[m, "card_token"].nunique()),
            "from": df.loc[m, "timestamp"].iloc[0], "to": df.loc[m, "timestamp"].iloc[-1],
        }

    sample = parity_sample(df, cfg["parity_sample_size"], cfg["parity_min_cards"])
    ref = RedisReference(schema)
    with open(tmp / "parity_sample.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for tx in sample.to_dict("records"):
            payload = {k: tx[k] for k in PAYLOAD if not pd.isna(tx[k])}
            f.write(json.dumps({"request": payload, "expected_features": ref.score(tx)}) + "\n")

    shutil.copy(SCHEMA_PATH, tmp / "feature_schema.yaml")
    manifest = {
        "dataset": cfg["dataset"], "version": version, "pipeline_version": PIPELINE_VERSION,
        "feature_schema_version": schema["version"], "config": cfg, "inputs_sha256": inputs,
        "environment": {"python": platform.python_version(), "pandas": pd.__version__,
                        "numpy": np.__version__, "pyarrow": pyarrow.__version__},
        "cleaning": cleaning, "splits": stats,
        "online_features": feature_names(schema), "offline_only_features": offline,
        "constant_features": [c for c in feats if feats[c].nunique() <= 1],
        "train_medians": medians,
        "artifacts_sha256": {p.relative_to(tmp).as_posix(): sha256_file(p)
                             for p in sorted(tmp.rglob("*")) if p.is_file()},
    }
    (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(final, ignore_errors=True)
    tmp.rename(final)
    return final
