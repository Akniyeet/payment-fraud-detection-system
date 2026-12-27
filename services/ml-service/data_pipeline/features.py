"""Sliding-window features defined by config/feature_schema.yaml.

Two implementations of the same contract:
  compute_features   - fast, vectorised, used to build the datasets
  RedisReference     - slow, one transaction at a time, exactly what Go + Redis must do
The leakage check compares them.
"""
from collections import defaultdict, deque

import numpy as np
import pandas as pd

EARTH_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def feature_names(schema: dict) -> list[str]:
    return [f["name"] for f in schema["features"]]


def compute_features(df: pd.DataFrame, schema: dict) -> pd.DataFrame:
    """`df` must have unique transaction_id. Each row only sees itself and earlier rows of its card."""
    if df.empty:
        raise ValueError("no transactions")
    d = df.sort_values(["card_token", "ts_ms", "transaction_id"], kind="stable")
    ts = d["ts_ms"].to_numpy()
    card = pd.factorize(d["card_token"])[0].astype("int64")
    pos = np.arange(len(d))

    # Put every card on its own stretch of one number line, far enough apart that a window
    # can never reach another card. Then one binary search finds every window start.
    longest = max(f.get("window_seconds", 0) for f in schema["features"]) * 1000
    line = card * (ts.max() - ts.min() + longest + 1) + (ts - ts.min())
    cents = np.round(d["amount"].to_numpy() * 100).astype("int64")  # integers: no float drift
    total = np.concatenate([[0], np.cumsum(cents)])

    out = {}
    for f in schema["features"]:
        kind, name = f["kind"], f["name"]
        if kind == "payload":
            col = d[name]
            out[name] = col.where(col.notna(), f["default"]).to_numpy() if "default" in f else col.to_numpy()
            continue
        if kind == "hour_utc":
            out[name] = ts // 3_600_000 % 24
            continue
        window = f["window_seconds"] * 1000
        start = np.searchsorted(line, line - window, side="right")
        if kind == "window_count":
            out[name] = pos - start + 1
        elif kind == "window_sum":
            out[name] = (total[pos + 1] - total[start]) / 100
        elif kind == "geo_velocity":
            prev = np.maximum(pos - 1, 0)
            lat, lon = d["geo_lat"].to_numpy(float), d["geo_lon"].to_numpy(float)
            hours = np.maximum(ts - ts[prev], f["min_elapsed_seconds"] * 1000) / 3_600_000
            speed = haversine_km(lat[prev], lon[prev], lat, lon) / hours
            out[name] = np.where((start < pos) & np.isfinite(speed), speed, f["default"])
        else:
            raise ValueError(f"unknown feature kind: {kind}")
    types = {f["name"]: f["dtype"] for f in schema["features"]}
    return pd.DataFrame(out, index=d.index).astype(types).reindex(df.index)


class RedisReference:
    """Online version: per-card state, transactions arrive one by one in replay order."""

    def __init__(self, schema: dict):
        self.schema = schema
        self.longest = max(f.get("window_seconds", 0) for f in schema["features"]) * 1000
        self.state = defaultdict(deque)  # cust:{card_token}:tx

    def score(self, tx: dict) -> dict:
        now, window = tx["ts_ms"], self.state[tx["card_token"]]
        while window and window[0][0] <= now - self.longest:
            window.popleft()
        previous = window[-1] if window else None
        window.append((now, round(tx["amount"] * 100), tx["geo_lat"], tx["geo_lon"]))
        out = {}
        for f in self.schema["features"]:
            kind, name = f["kind"], f["name"]
            if kind == "payload":
                out[name] = f["default"] if "default" in f and pd.isna(tx[name]) else tx[name]
                continue
            if kind == "hour_utc":
                out[name] = now // 3_600_000 % 24
                continue
            limit = now - f["window_seconds"] * 1000
            inside = [e for e in window if e[0] > limit]
            if kind == "window_count":
                out[name] = len(inside)
            elif kind == "window_sum":
                out[name] = sum(e[1] for e in inside) / 100
            else:
                out[name] = f["default"]
                if previous and previous[0] > limit:
                    hours = max(now - previous[0], f["min_elapsed_seconds"] * 1000) / 3_600_000
                    speed = float(haversine_km(previous[2], previous[3], tx["geo_lat"], tx["geo_lon"])) / hours
                    out[name] = speed if np.isfinite(speed) else f["default"]
        return out
