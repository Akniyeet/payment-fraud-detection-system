"""Train the LightGBM baseline, compare it with rules B1, write the model, metadata and report."""
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import lightgbm as lgb
import numpy as np
import sklearn
import yaml
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

from . import evaluate as ev
from .data import CATEGORICAL, contract_features, encode, load, time_cut
from .report import render
from .rules import fit_rules, score_rules


def weight(kind: str, y: np.ndarray) -> float:
    ratio = float((y == 0).sum() / (y == 1).sum())
    return {"none": 1.0, "sqrt": ratio ** 0.5, "full": ratio}[kind]


def fit_model(cfg, features, x_fit, y_fit, x_tune, y_tune, class_weight) -> lgb.Booster:
    params = {**cfg["lightgbm"], "scale_pos_weight": weight(class_weight, y_fit), "seed": cfg["seed"],
              "deterministic": True, "force_row_wise": True, "verbose": -1}
    train = lgb.Dataset(x_fit, y_fit, feature_name=features, categorical_feature=[CATEGORICAL])
    tune = train.create_valid(x_tune, y_tune)
    return lgb.train(params, train, cfg["max_rounds"], valid_sets=[tune],
                     callbacks=[lgb.early_stopping(cfg["early_stopping_rounds"], verbose=False)])


def fit_calibration(raw: np.ndarray, y: np.ndarray) -> dict:
    """Platt scaling. Class weights inflate raw probabilities, and the fixed 0.35 / 0.80 thresholds
    need real ones. Two numbers, order of transactions unchanged, model file stays native."""
    lr = LogisticRegression(C=1e6).fit(raw.reshape(-1, 1), y)
    return {"method": "platt", "a": float(lr.coef_[0, 0]), "b": float(lr.intercept_[0])}


def probability(model: lgb.Booster, calibration: dict, x: np.ndarray) -> np.ndarray:
    return expit(calibration["a"] * model.predict(x, raw_score=True) + calibration["b"])


def run(data_dir: Path, config_path: Path, out_root: Path) -> Path:
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    contract, schema_version = contract_features(data_dir)
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    x, y = load(data_dir, "train")
    fit = time_cut(x, cfg["tune_share_of_train"])
    categories = sorted(x.loc[fit, CATEGORICAL].unique())
    x_val, y_val = load(data_dir, "val")
    amount = x_val["amount"].to_numpy()

    def matrices(features):
        full = encode(x, features, categories)
        return full[fit], full[~fit], encode(x_val, features, categories)

    # 1. Served model: contract features only
    x_fit, x_tune, x_v = matrices(contract)
    weights_table, models = {}, {}
    for kind in ("none", "sqrt", "full"):
        models[kind] = fit_model(cfg, contract, x_fit, y[fit], x_tune, y[~fit], kind)
        weights_table[kind] = {
            "scale_pos_weight": round(weight(kind, y[fit]), 2), "trees": models[kind].best_iteration,
            "tune_pr_auc": ev.ranking(y[~fit], models[kind].predict(x_tune, raw_score=True))["pr_auc"]}
    model = models[cfg["class_weight"]]
    calibration = fit_calibration(model.predict(x_tune, raw_score=True), y[~fit])
    p_tune, p_val = (probability(model, calibration, m) for m in (x_tune, x_v))

    # 2. Rules baseline
    rules = fit_rules(x[fit], y[fit], cfg["rules_b1"])
    b1 = score_rules(x_val, rules)

    # 3. What hour_of_day adds: the same training without it (feature schema 1.0.0)
    no_hour = [f for f in contract if f != "hour_of_day"]
    n_fit, n_tune, n_v = matrices(no_hour)
    p_no_hour = fit_model(cfg, no_hour, n_fit, y[fit], n_tune, y[~fit],
                          cfg["class_weight"]).predict(n_v, raw_score=True)

    th = cfg["thresholds"]
    b1_any = ev.flagged(y_val, b1 > 0, amount)
    operating = {}
    for target in (0.04, 0.01, 0.001):
        t = ev.threshold_for_fpr(y[~fit], p_tune, target)
        operating[str(target)] = {"threshold": t, **ev.flagged(y_val, p_val >= t, amount)}
    gain = model.feature_importance("gain", iteration=model.best_iteration)
    metrics = {
        "split": "val", "rows": len(y_val), "fraud": int(y_val.sum()), "fraud_rate": float(y_val.mean()),
        "lightgbm": ev.ranking(y_val, p_val), "rules_b1": ev.ranking(y_val, b1),
        "lightgbm_without_hour": ev.ranking(y_val, p_no_hour),
        "at_srs_thresholds": {
            "lightgbm": ev.flagged(y_val, p_val >= th["manual_review"], amount),
            "rules_b1": ev.flagged(y_val, b1 >= th["manual_review"], amount)},
        "tiers": {"lightgbm": ev.tiers(y_val, p_val, th["manual_review"], th["decline"]),
                  "rules_b1": ev.tiers(y_val, b1, th["manual_review"], th["decline"])},
        "rules_b1_any_rule": b1_any,
        "lightgbm_fpr_at_b1_recall": ev.fpr_at_recall(y_val, p_val, b1_any["recall"]),
        "lightgbm_recall_at_b1_fpr": ev.recall_at_fpr(y_val, p_val, b1_any["fpr"]),
        "recall_gap_vs_b1_at_fpr_1pct": ev.bootstrap_recall_gap(
            y_val, p_val, b1, 0.01, cfg["bootstrap_samples"], cfg["seed"]),
        "recall_gap_hour_at_fpr_0.1pct": ev.bootstrap_recall_gap(
            y_val, p_val, p_no_hour, 0.001, cfg["bootstrap_samples"], cfg["seed"]),
        "operating_points_from_tune": operating, "calibration_check": ev.reliability(y_val, p_val),
        "class_weight_comparison": weights_table,
        "importance_gain_share": dict(sorted(zip(contract, (gain / gain.sum()).round(4).tolist()),
                                             key=lambda kv: -kv[1])),
    }

    out = out_root / cfg["model_version"]
    out.mkdir(parents=True, exist_ok=True)
    model.save_model(out / "model.txt", num_iteration=model.best_iteration)
    reloaded = lgb.Booster(model_file=out / "model.txt")
    if not np.array_equal(probability(reloaded, calibration, x_v), p_val):
        raise RuntimeError("saved model does not reproduce its own predictions")

    meta = {
        "model_version": cfg["model_version"], "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_sha256": hashlib.sha256((out / "model.txt").read_bytes()).hexdigest(),
        "features": contract, "feature_schema_version": schema_version,
        "categories": {CATEGORICAL: categories}, "calibration": calibration, "thresholds": th,
        "trees": model.best_iteration, "hyperparameters": model.params, "class_weight": cfg["class_weight"],
        "data": {"dataset": manifest["dataset"], "version": manifest["version"],
                 "fit_rows": int(fit.sum()), "tune_rows": int((~fit).sum()),
                 "tune_from": x.loc[~fit, "timestamp"].iloc[0]},
        "libraries": {"python": platform.python_version(), "platform": platform.system() + "-" + platform.machine(),
                      "lightgbm": lgb.__version__, "numpy": np.__version__, "scikit-learn": sklearn.__version__},
    }
    for name, obj in (("metadata.json", meta), ("metrics.json", metrics)):
        (out / name).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    (out / "rules_b1.yaml").write_text(
        "# Rules baseline B1 fitted on the training split. Input for the Go rules engine (PFD-16).\n"
        "# rule risk = highest weight among its fired levels; score = 1 - product(1 - rule risk)\n" + yaml.safe_dump(rules, sort_keys=False),
        encoding="utf-8")
    (out / "evaluation_report.md").write_text(render(cfg, meta, metrics, rules), encoding="utf-8")
    return out
