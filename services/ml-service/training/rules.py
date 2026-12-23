"""Heuristic rules baseline B1. Uses only the feature contract plus the hour of `timestamp`,
so the Go gateway can compute exactly the same rules (PFD-16)."""
from itertools import product

import numpy as np
import pandas as pd


def fire(name: str, x: pd.DataFrame, p: dict, night: list[int]) -> np.ndarray:
    if name == "night_large_amount":
        hit = x["hour_of_day"].isin(night) & (x["amount"] >= p["min_amount"])
    elif name == "velocity_1h_high":
        hit = x["card_1hr_count"] >= p["min_count"]
    elif name == "amount_spike":  # against the average of the card's OTHER payments in 24 h
        others = x["card_24hr_count"] - 1
        average = (x["card_24hr_spend"] - x["amount"]) / others.where(others > 0)
        hit = (x["amount"] >= p["min_amount"]) & (x["amount"] >= p["min_ratio"] * average)
    elif name == "impossible_travel":
        hit = x["ip_velocity_kmh"] >= p["min_kmh"]
    elif name == "small_payment_burst":
        hit = (x["card_1hr_count"] >= p["min_count"]) & (
            x["card_24hr_spend"] / x["card_24hr_count"] <= p["max_average"])
    else:
        raise ValueError(f"unknown rule: {name}")
    return hit.to_numpy(dtype=bool)


def fit_rules(x: pd.DataFrame, y: np.ndarray, cfg: dict) -> dict:
    """Choose thresholds and weights on training data. The weight of a level is the fraud share among
    payments that reach this level but no stricter one."""
    fraud, night, rules = y == 1, cfg["night_hours_utc"], {}
    for name, grid in cfg["grid"].items():
        candidates = []
        for values in product(*grid.values()):
            params = dict(zip(grid, values))
            hit = fire(name, x, params, night)
            candidates.append((float(hit[fraud].mean()), float(hit[~fraud].mean()), params, hit))
        levels, covered = [], np.zeros(len(x), dtype=bool)
        for budget in sorted(cfg["fpr_levels"]):
            allowed = [c for c in candidates if c[1] <= budget and c[0] > 0]
            if not allowed:
                continue
            recall, fpr, params, hit = max(allowed, key=lambda c: (c[0], -c[1]))
            band = hit & ~covered
            if params in [lv["params"] for lv in levels] or not band.any():
                continue
            covered |= hit
            w = float(fraud[band].mean())
            if w >= cfg["min_weight"]:
                levels.append({"params": params, "weight": round(w, 4),
                               "train_recall": round(recall, 4), "train_fpr": round(fpr, 5)})
        if levels:
            rules[name] = levels
    return {"night_hours_utc": night, "rules": rules}


def score_rules(x: pd.DataFrame, fitted: dict) -> np.ndarray:
    """Risk score in [0, 1]. Each rule gives the highest weight among its fired levels;
    rules are combined as 1 - product of (1 - weight)."""
    safe = np.ones(len(x))
    for name, levels in fitted["rules"].items():
        risk = np.zeros(len(x))
        for lv in levels:
            hit = fire(name, x, lv["params"], fitted["night_hours_utc"])
            risk = np.where(hit, np.maximum(risk, lv["weight"]), risk)
        safe *= 1 - risk
    return 1 - safe
