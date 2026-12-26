"""Metrics on labelled scores."""
import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve


def recall_at_fpr(y, s, max_fpr: float) -> float:
    fpr, tpr, _ = roc_curve(y, s, drop_intermediate=False)
    return float(tpr[fpr <= max_fpr].max())


def fpr_at_recall(y, s, min_recall: float) -> float:
    fpr, tpr, _ = roc_curve(y, s, drop_intermediate=False)
    return float(fpr[tpr >= min_recall].min())


def threshold_for_fpr(y, s, max_fpr: float) -> float:
    fpr, _, thr = roc_curve(y, s, drop_intermediate=False)
    return float(thr[np.flatnonzero(fpr <= max_fpr)[-1]])


def ranking(y, s) -> dict:
    return {"pr_auc": float(average_precision_score(y, s)), "roc_auc": float(roc_auc_score(y, s)),
            "recall_at_fpr_4pct": recall_at_fpr(y, s, 0.04), "recall_at_fpr_1pct": recall_at_fpr(y, s, 0.01),
            "recall_at_fpr_0.1pct": recall_at_fpr(y, s, 0.001)}


def flagged(y, hit, amount) -> dict:
    """Confusion matrix when `hit` transactions are flagged (reviewed or declined)."""
    y, hit = np.asarray(y) == 1, np.asarray(hit, dtype=bool)
    tp, fp, fn, tn = (int(v.sum()) for v in (hit & y, hit & ~y, ~hit & y, ~hit & ~y))
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "recall": tp / (tp + fn), "fpr": fp / (fp + tn),
            "precision": tp / (tp + fp) if tp + fp else 0.0,
            "prevented_loss": float(amount[hit & y].sum() / amount[y].sum())}


def tiers(y, s, review: float, decline: float) -> dict:
    s, y = np.asarray(s), np.asarray(y)
    masks = {"ALLOW": s < review, "MANUAL_REVIEW": (s >= review) & (s < decline), "DECLINE": s >= decline}
    return {k: {"legit": int((m & (y == 0)).sum()), "fraud": int((m & (y == 1)).sum())} for k, m in masks.items()}


def reliability(y, p, edges=(0, 0.01, 0.05, 0.2, 0.35, 0.8, 1.0000001)) -> dict:
    p, y = np.asarray(p), np.asarray(y)
    rows = []
    for lo, hi in zip(edges, edges[1:]):
        m = (p >= lo) & (p < hi)
        if m.any():
            rows.append({"from": lo, "to": min(hi, 1.0), "count": int(m.sum()),
                         "mean_predicted": float(p[m].mean()), "actual_fraud_rate": float(y[m].mean())})
    return {"brier": float(brier_score_loss(y, p)), "bins": rows}


def bootstrap_recall_gap(y, a, b, max_fpr: float, samples: int, seed: int) -> dict:
    """Paired bootstrap: recall(a) - recall(b) at the same FPR, both on the same resampled rows."""
    y, rng = np.asarray(y) == 1, np.random.default_rng(seed)
    prepared = []
    for s in (np.asarray(a), np.asarray(b)):
        order = np.argsort(-s, kind="stable")
        last_of_tie = np.append(s[order][1:] != s[order][:-1], True)
        prepared.append((order, last_of_tie))
    gaps = np.empty(samples)
    for i in range(samples):
        w = np.bincount(rng.integers(0, len(y), len(y)), minlength=len(y))
        recalls = []
        for order, last in prepared:
            wo, yo = w[order], y[order]
            tp, fp = np.cumsum(wo * yo), np.cumsum(wo * ~yo)
            ok = last & (fp <= max_fpr * fp[-1])
            recalls.append(tp[ok].max() / tp[-1] if ok.any() else 0.0)
        gaps[i] = recalls[0] - recalls[1]
    return {"mean": float(gaps.mean()), "ci95": [float(q) for q in np.quantile(gaps, [0.025, 0.975])]}
