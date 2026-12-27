import gzip
import json

import numpy as np
import pandas as pd
import pytest
import yaml

from data_pipeline.adapters import clean, hash_card
from data_pipeline.build import SCHEMA_PATH, build
from data_pipeline.checks import run_checks
from data_pipeline.features import RedisReference, compute_features
from data_pipeline.split import temporal_split

SALT = "unit-test-salt-0123456789"
CONFIG = SCHEMA_PATH.parent
SCHEMA = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
RATIOS = {"train": 0.7, "val": 0.15, "test": 0.15}
HOUR = 3_600_000


def txs(times_ms, card="A", amount=10.0, lat=43.0, lon=76.0):
    n = len(times_ms)
    return pd.DataFrame({"transaction_id": [f"{card}{i:04d}" for i in range(n)], "card_token": card,
                         "ts_ms": times_ms, "amount": amount, "merchant_category_code": "5411",
                         "geo_lat": lat, "geo_lon": lon})


def test_srs_example_ten_transactions_in_a_minute():
    f = compute_features(txs([i * 6000 for i in range(10)]), SCHEMA)
    assert f["card_1hr_count"].tolist() == list(range(1, 11))
    assert f["card_24hr_spend"].iloc[-1] == 100.0


@pytest.mark.parametrize("name,window", [("card_1hr_count", HOUR), ("card_24hr_count", 24 * HOUR),
                                         ("card_7d_count", 168 * HOUR)])
def test_window_boundary(name, window):
    assert compute_features(txs([0, window - 1]), SCHEMA)[name].iloc[1] == 2
    assert compute_features(txs([0, window]), SCHEMA)[name].iloc[1] == 1


def test_hour_of_day_is_utc():
    ms = [pd.Timestamp(t).value // 1_000_000 for t in
          ("2020-01-01T00:00:00Z", "2020-01-01T23:59:59.999Z", "2020-01-02T02:30:00+05:00")]
    d = txs(sorted(ms))
    assert sorted(compute_features(d, SCHEMA)["hour_of_day"]) == [0, 21, 23]
    assert RedisReference(SCHEMA).score(d.iloc[0].to_dict())["hour_of_day"] == 0


def test_cards_do_not_mix():
    f = compute_features(pd.concat([txs([0, 1000], "A"), txs([500, 1500], "B")], ignore_index=True), SCHEMA)
    assert f["card_7d_count"].tolist() == [1, 2, 1, 2]


def test_ip_velocity():
    d = txs([0, HOUR])
    d.loc[1, "geo_lat"] = 44.0  # one degree of latitude is about 111.2 km
    assert compute_features(d, SCHEMA)["ip_velocity_kmh"].tolist() == pytest.approx([0.0, 111.195], abs=0.01)


def test_fast_and_online_versions_agree_and_ignore_the_future():
    r = np.random.default_rng(1)
    n = 2000
    d = txs(np.sort(r.integers(0, 60, n)) * 6 * HOUR)
    d["card_token"] = r.choice(list("ABCDE"), n)
    d["amount"] = r.uniform(1, 500, n).round(2)
    d["geo_lat"], d["geo_lon"] = r.uniform(40, 50, n), r.uniform(60, 80, n)
    d = d.sort_values(["ts_ms", "transaction_id"], ignore_index=True)
    full = compute_features(d, SCHEMA)
    ref = RedisReference(SCHEMA)
    online = pd.DataFrame([ref.score(t) for t in d.to_dict("records")])
    pd.testing.assert_frame_equal(full, online, check_dtype=False)
    pd.testing.assert_frame_equal(full.iloc[:1200], compute_features(d.iloc[:1200], SCHEMA))


def test_equal_timestamps_stay_together():
    ts = pd.Series([0] * 5 + [1] * 60 + [2] * 20 + [3] * 15)
    s = temporal_split(ts, RATIOS)
    assert ts.groupby(s).agg(["min", "max"]).loc[["train", "val", "test"]].values.tolist() == [[0, 1], [2, 2], [3, 3]]


def test_split_refuses_bad_input():
    with pytest.raises(ValueError, match="sorted"):
        temporal_split(pd.Series([3, 1, 2]), RATIOS)
    with pytest.raises(ValueError, match="empty"):
        temporal_split(pd.Series([1] * 100), RATIOS)


def test_cleaning_counts_every_reason():
    d = txs([5, 4, 3, 2, 1])
    d["is_fraud"] = [0, 1, 0, 0, 0]
    d["ts_ms"] = d["ts_ms"].astype("Int64")
    d.loc[2, "amount"] = -1
    d.loc[3, "ts_ms"] = pd.NA
    d.loc[4, "transaction_id"] = d.loc[0, "transaction_id"]
    out, rep = clean(d)
    assert out["ts_ms"].tolist() == [4, 5]
    assert (rep["dropped_bad_amount"], rep["dropped_missing_id_card_or_time"],
            rep["dropped_duplicate_transaction_id"]) == (1, 1, 1)


def test_build_is_reproducible_and_passes_checks(sparkov_raw, tmp_path):
    a = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "a", SALT)
    b = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "b", SALT)
    assert a.name == b.name
    assert (a / "manifest.json").read_bytes() == (b / "manifest.json").read_bytes()
    ok, log = run_checks(a)
    assert ok, log
    assert len((a / "parity_sample.jsonl").read_text().splitlines()) == 1000
    other = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "a", SALT + "x")
    assert other.name != a.name


def replay_parity(v, change=lambda tx: tx):
    """Share of parity rows an online implementation gets right, starting from empty state."""
    ref, right = RedisReference(SCHEMA), []
    rows = [json.loads(x) for x in (v / "parity_sample.jsonl").read_text().splitlines()]
    for row in rows:
        tx = {**row["request"], "ts_ms": pd.Timestamp(row["request"]["timestamp"]).value // 1_000_000}
        right.append(ref.score(change(tx)) == row["expected_features"])
    return rows, np.mean(right)


def test_parity_sample_catches_broken_implementations(sparkov_raw, tmp_path):
    v = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "o", SALT)
    rows, share = replay_parity(v)
    cards = [r["request"]["card_token"] for r in rows]
    assert share == 1.0 and len(rows) == 1000 and len(set(cards)) >= 10
    assert sum(a != b for a, b in zip(cards, cards[1:])) > 500  # cards really alternate
    assert replay_parity(v, lambda tx: {**tx, "card_token": "same"})[1] < 1.0  # mixed cards
    # windows must also expire, otherwise a missing cleanup would go unnoticed
    assert max(r["expected_features"]["card_7d_count"] for r in rows) < max(map(cards.count, set(cards)))


def test_no_raw_card_number_or_label_in_replay(sparkov_raw, tmp_path):
    v = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "o", SALT)
    text = gzip.open(v / "replay" / "test.jsonl.gz", "rt").read()
    assert "40000000000000" not in text and "Jane" not in text and "fraud" not in text
    assert hash_card("4000000000000001", SALT) in text


def test_check_detects_leakage(sparkov_raw, tmp_path):
    """The check must be able to fail: put a feature computed with future data into val."""
    v = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "o", SALT)
    p = v / "features" / "val.parquet"
    d = pd.read_parquet(p)
    d["card_7d_count"] = d.groupby("card_token")["card_7d_count"].transform("max")
    d.to_parquet(p, index=False)
    ok, log = run_checks(v)
    assert not ok and "[FAIL] features equal past-only online replay" in log


def test_check_detects_time_overlap(sparkov_raw, tmp_path):
    v = build(CONFIG / "sparkov.yaml", sparkov_raw, tmp_path / "o", SALT)
    tr, va = (pd.read_parquet(v / "features" / f"{s}.parquet") for s in ("train", "val"))
    pd.concat([tr, va.head(1)]).to_parquet(v / "features" / "train.parquet", index=False)
    ok, log = run_checks(v)
    assert not ok and "[FAIL] max(train.timestamp) < min(val.timestamp)" in log


@pytest.mark.parametrize("impute", ["keep", "median"])
def test_ieee_cis(tmp_path, impute):
    r, n = np.random.default_rng(2), 3000
    raw = tmp_path / "raw"
    raw.mkdir()
    c1 = r.uniform(0, 5, n)
    c1[::7] = np.nan
    c1[-900:] += 1000  # later data is very different: medians must come from train only
    pd.DataFrame({"TransactionID": range(n), "isFraud": (r.random(n) < 0.035).astype(int),
                  "TransactionDT": 86400 + np.sort(r.integers(0, 180 * 86400, n)),
                  "TransactionAmt": r.uniform(1, 300, n).round(3), "ProductCD": "W",
                  "card1": r.integers(1000, 1020, n), "card4": "visa", "addr1": 299.0, "D1": 0.0,
                  "C1": c1, "V1": 1.0}).to_csv(raw / "train_transaction.csv", index=False)
    pd.DataFrame({"TransactionID": range(0, n, 4), "DeviceType": "mobile"}).to_csv(
        raw / "train_identity.csv", index=False)
    cfg = yaml.safe_load((CONFIG / "ieee_cis.yaml").read_text())
    cfg["offline_only_impute"] = impute
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(cfg))
    v = build(path, raw, tmp_path / "o", SALT)
    ok, log = run_checks(v)
    assert ok, log
    m = json.loads((v / "manifest.json").read_text())
    assert "ip_velocity_kmh" in m["constant_features"]
    val = pd.read_parquet(v / "features" / "val.parquet")
    assert "offline_V1" not in val and val["offline_C1"].isna().any() == (impute == "keep")
    if impute == "median":
        assert m["train_medians"]["offline_C1"] < 5
        assert not val.isna().any().any()
