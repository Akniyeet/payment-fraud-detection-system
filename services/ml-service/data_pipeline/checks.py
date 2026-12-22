"""Leakage and consistency checks on finished artifacts. Reads files only, trusts nothing in memory."""
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .build import sha256_file
from .features import RedisReference, feature_names
from .split import SPLITS

FORBIDDEN = ("fraud", "label", "target")


def run_checks(version_dir: Path, sample_cards: int = 50) -> tuple[bool, str]:
    """Returns (passed, log text) and writes leakage_check.log next to the artifacts."""
    lines, ok = [], True

    def check(name, passed, detail=""):
        nonlocal ok
        ok &= bool(passed)
        lines.append(f"[{'PASS' if passed else 'FAIL'}] {name}" + (f" | {detail}" if detail else ""))

    manifest = json.loads((version_dir / "manifest.json").read_text(encoding="utf-8"))
    schema = yaml.safe_load((version_dir / "feature_schema.yaml").read_text(encoding="utf-8"))
    feats = {s: pd.read_parquet(version_dir / "features" / f"{s}.parquet") for s in SPLITS}
    labels = {s: pd.read_parquet(version_dir / "labels" / f"{s}.parquet") for s in SPLITS}
    lines.append(f"dataset={manifest['dataset']} version={manifest['version']}")

    changed = [f for f, h in manifest["artifacts_sha256"].items() if sha256_file(version_dir / f) != h]
    check("artifact checksums match manifest", not changed, ", ".join(changed))

    t = {s: pd.to_datetime(feats[s]["timestamp"], utc=True) for s in SPLITS}
    check("max(train.timestamp) < min(val.timestamp)", t["train"].max() < t["val"].min(),
          f"{t['train'].max()} < {t['val'].min()}")
    check("max(val.timestamp) < min(test.timestamp)", t["val"].max() < t["test"].min(),
          f"{t['val'].max()} < {t['test'].min()}")
    check("rows sorted by time inside each split", all(t[s].is_monotonic_increasing for s in SPLITS))

    ids = pd.concat([feats[s]["transaction_id"] for s in SPLITS])
    check("no transaction_id in more than one split", ids.is_unique, f"{len(ids)} unique ids")
    for s in SPLITS:
        check(f"{s}: labels align with features",
              feats[s]["transaction_id"].tolist() == labels[s]["transaction_id"].tolist())

    share = {s: len(feats[s]) / len(ids) for s in SPLITS}
    check("split sizes within 1 pp of config",
          all(abs(share[s] - manifest["config"]["split"][s]) <= 0.01 for s in SPLITS),
          ", ".join(f"{s}={share[s]:.2%}" for s in SPLITS))

    bad = [c for s in SPLITS for c in feats[s].columns if any(w in c.lower() for w in FORBIDDEN)]
    check("no label column in feature files", not bad, ", ".join(bad))
    names, dtypes = feature_names(schema), {f["name"]: f["dtype"] for f in schema["features"]}
    check("feature names and types match feature_schema.yaml", all(
        list(feats[s].columns[3:3 + len(names)]) == names
        and all(pd.api.types.is_string_dtype(feats[s][c]) if d == "string" else str(feats[s][c].dtype) == d
                for c, d in dtypes.items()) for s in SPLITS))
    check("no missing values in online features", not any(feats[s][names].isna().any().any() for s in SPLITS))

    # Replay the real payload files through the online implementation for a sample of cards.
    # It only ever knows the past, so equality proves the features contain no future data.
    cards = feats["test"]["card_token"].drop_duplicates()
    cards = set(cards.sample(min(sample_cards, len(cards)), random_state=0))
    expected = pd.concat([f[f["card_token"].isin(cards)] for f in feats.values()]).set_index("transaction_id")
    ref, got, leaked, counts = RedisReference(schema), {}, set(), {}
    for s in SPLITS:
        counts[s] = 0
        with gzip.open(version_dir / "replay" / f"{s}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                tx = json.loads(line)
                counts[s] += 1
                leaked |= {k for k in tx if any(w in k.lower() for w in FORBIDDEN)}
                if tx["card_token"] in cards:
                    tx["ts_ms"] = pd.Timestamp(tx["timestamp"]).value // 1_000_000
                    for k in ("geo_lat", "geo_lon", "merchant_category_code"):
                        tx.setdefault(k, np.nan)
                    got[tx["transaction_id"]] = ref.score(tx)
    check("no label field in replay payloads", not leaked, ", ".join(sorted(leaked)))
    check("replay row counts match features", all(counts[s] == len(feats[s]) for s in SPLITS))
    actual = pd.DataFrame.from_dict(got, orient="index").reindex(expected.index)
    diff = [c for c in names if not (
        (actual[c] == expected[c]).all() if dtypes[c] == "string"
        else np.allclose(actual[c].astype(float), expected[c], rtol=1e-6, atol=1e-6))]
    check("features equal past-only online replay", not diff,
          ", ".join(diff) or f"{len(cards)} cards, {len(expected)} transactions")

    train_cards = set(feats["train"]["card_token"])
    for s in ("val", "test"):
        known = feats[s]["card_token"].isin(train_cards).mean()
        lines.append(f"[INFO] {s}: {known:.1%} of transactions belong to cards already seen in train (expected)")
    if manifest["constant_features"]:
        lines.append(f"[INFO] constant features, useless for this dataset: {', '.join(manifest['constant_features'])}")
    for s, v in manifest["splits"].items():
        lines.append(f"[INFO] {s}: rows={v['rows']} share={v['share']:.2%} fraud={v['fraud_rows']} "
                     f"fraud_rate={v['fraud_rate']:.4%} cards={v['cards']} {v['from']} .. {v['to']}")
    lines.append("RESULT: " + ("PASS" if ok else "FAIL"))
    log = "\n".join(lines) + "\n"
    (version_dir / "leakage_check.log").write_text(log, encoding="utf-8")
    return ok, log
