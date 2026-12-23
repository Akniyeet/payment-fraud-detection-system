import json

import numpy as np
import pandas as pd
import pytest
import yaml
from conftest import fake_sparkov

from data_pipeline.build import SCHEMA_PATH, build
from training import evaluate as ev
from training.data import encode, load
from training.rules import fire, fit_rules, score_rules
from training.train import run


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    root = tmp_path_factory.mktemp("ds")
    fake_sparkov(root / "raw", n=20000, cards=60)
    for name in ("fraudTrain.csv", "fraudTest.csv"):  # give the model something to learn
        d = pd.read_csv(root / "raw" / name)
        d["is_fraud"] = ((d["amt"] > 150) & (d["trans_num"].str[-1].isin(list("0123456789")))).astype(int)
        d.to_csv(root / "raw" / name, index=False)
    return build(SCHEMA_PATH.parent / "sparkov.yaml", root / "raw", root / "out", "unit-test-salt-0123456789")


@pytest.fixture(scope="module")
def config(tmp_path_factory):
    from training import train
    from pathlib import Path
    cfg = yaml.safe_load((Path(train.__file__).parent / "config.yaml").read_text())
    cfg.update(max_rounds=40, bootstrap_samples=20)
    path = tmp_path_factory.mktemp("cfg") / "config.yaml"
    path.write_text(yaml.safe_dump(cfg))
    return path


def test_training_is_reproducible_and_beats_rules(dataset, config, tmp_path):
    a, b = run(dataset, config, tmp_path / "a"), run(dataset, config, tmp_path / "b")
    for name in ("model.txt", "metrics.json", "rules_b1.yaml", "evaluation_report.md"):
        assert (a / name).read_bytes() == (b / name).read_bytes(), name
    meta, m = (json.loads((a / f).read_text()) for f in ("metadata.json", "metrics.json"))
    assert len(meta["features"]) == 7 and "hour_of_day" not in meta["features"]
    assert {"trained_at", "hyperparameters", "model_version", "model_sha256"} <= meta.keys()
    assert m["lightgbm"]["pr_auc"] > m["rules_b1"]["pr_auc"]
    assert sum(v["legit"] + v["fraud"] for v in m["tiers"]["lightgbm"].values()) == m["rows"]


def test_test_split_is_locked(dataset, config, tmp_path):
    with pytest.raises(ValueError, match="locked"):
        load(dataset, "test")
    for kind in ("features", "labels"):  # training must work even when test files do not exist
        (dataset / kind / "test.parquet").rename(dataset / kind / "hidden")
    try:
        run(dataset, config, tmp_path)
    finally:
        for kind in ("features", "labels"):
            (dataset / kind / "hidden").rename(dataset / kind / "test.parquet")


def test_changed_data_is_refused(dataset):
    p = dataset / "labels" / "val.parquet"
    original = p.read_bytes()
    d = pd.read_parquet(p)
    d["is_fraud"] = 0
    d.to_parquet(p, index=False)
    try:
        with pytest.raises(ValueError, match="manifest"):
            load(dataset, "val")
    finally:
        p.write_bytes(original)


def test_encode_order_and_unknown_category():
    x = pd.DataFrame({"amount": [5.0, 6.0], "merchant_category_code": ["5411", "9999"]})
    m = encode(x, ["merchant_category_code", "amount"], ["4722", "5411"])
    assert m[0].tolist() == [1.0, 5.0] and np.isnan(m[1, 0]) and m[1, 1] == 6.0


def tx(**kw):
    base = dict(amount=10.0, hour_of_day=12, card_1hr_count=1, card_24hr_count=1, card_24hr_spend=10.0,
                ip_velocity_kmh=0.0)
    return pd.DataFrame([{**base, **kw}])


@pytest.mark.parametrize("name,params,yes,no", [
    ("night_large_amount", {"min_amount": 200}, dict(hour_of_day=23, amount=200.0), dict(hour_of_day=12, amount=900.0)),
    ("velocity_1h_high", {"min_count": 3}, dict(card_1hr_count=3), dict(card_1hr_count=2)),
    ("amount_spike", {"min_ratio": 5, "min_amount": 100},
     dict(amount=100.0, card_24hr_count=3, card_24hr_spend=140.0), dict(amount=900.0, card_24hr_spend=900.0)),
    ("impossible_travel", {"min_kmh": 900}, dict(ip_velocity_kmh=900.0), dict(ip_velocity_kmh=899.0)),
    ("small_payment_burst", {"min_count": 3, "max_average": 5},
     dict(card_1hr_count=3, card_24hr_count=3, card_24hr_spend=15.0), dict(card_1hr_count=3, card_24hr_count=3, card_24hr_spend=16.0)),
])
def test_rules(name, params, yes, no):
    assert fire(name, tx(**yes), params, [22, 23])[0] and not fire(name, tx(**no), params, [22, 23])[0]


def test_rule_score_combines_weights():
    fitted = {"night_hours_utc": [23], "rules": {
        "night_large_amount": [{"params": {"min_amount": 9}, "weight": 0.5}, {"params": {"min_amount": 5}, "weight": 0.2}],
        "velocity_1h_high": [{"params": {"min_count": 1}, "weight": 0.4}]}}
    assert score_rules(tx(hour_of_day=23), fitted)[0] == pytest.approx(0.7)
    assert score_rules(tx(), fitted)[0] == pytest.approx(0.4)


def test_metrics_by_hand():
    y, s = np.array([0] * 100 + [1] * 4), np.array([0.1] * 98 + [0.6, 0.9] + [0.2, 0.7, 0.95, 0.97])
    assert ev.recall_at_fpr(y, s, 0.01) == 0.75
    assert ev.recall_at_fpr(y, s, 0.0) == 0.5
    c = ev.flagged(y, s >= 0.35, np.ones(104))
    assert (c["tp"], c["fp"], c["fn"], c["tn"]) == (3, 2, 1, 98)
    assert ev.tiers(y, s, 0.35, 0.8)["DECLINE"] == {"legit": 1, "fraud": 2}
    assert ev.bootstrap_recall_gap(y, s, s, 0.01, 10, 0)["mean"] == 0
