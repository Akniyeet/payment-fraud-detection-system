"""Raw dataset -> one canonical table. Everything dataset-specific lives here."""
import hashlib
import hmac
import re
import uuid
from pathlib import Path

import numpy as np
import pandas as pd

CANONICAL = ["transaction_id", "card_token", "ts_ms", "amount", "currency", "merchant_id",
             "merchant_category_code", "geo_lat", "geo_lon", "is_fraud"]


def hash_card(value: str, salt: str) -> str:
    """Keyed SHA-256 (HMAC). A plain hash of a 16-digit PAN can be brute-forced."""
    return hmac.new(salt.encode(), value.encode(), hashlib.sha256).hexdigest()


def hash_cards(col: pd.Series, salt: str) -> pd.Series:
    return col.map({v: hash_card(v, salt) for v in col.dropna().unique()})


def make_uuid(value: str) -> str:
    """Stable UUIDv4-shaped id, because the API contract requires a UUID."""
    return str(uuid.UUID(bytes=hashlib.sha256(value.encode()).digest()[:16], version=4))


def _to_ms(ts: pd.Series) -> pd.Series:
    """Datetimes -> epoch ms; unparseable values become <NA>."""
    ms = (ts - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)
    return ms.astype("Int64")


def load_sparkov(raw_dir: Path, cfg: dict, salt: str) -> pd.DataFrame:
    use = ["trans_date_trans_time", "cc_num", "merchant", "category", "amt",
           "merch_lat", "merch_long", "trans_num", "is_fraud"]  # names, address, dob are never read
    raw = pd.concat([pd.read_csv(raw_dir / f, usecols=use, dtype={"cc_num": "string"})
                     for f in cfg["inputs"]], ignore_index=True)
    unknown = set(raw["category"].dropna()) - set(cfg["mcc_map"])
    if unknown:
        raise ValueError(f"categories missing from mcc_map: {sorted(unknown)}")
    return pd.DataFrame({
        "transaction_id": raw["trans_num"].map(make_uuid, na_action="ignore"),
        "card_token": hash_cards(raw["cc_num"], salt),
        # unix_time in this dataset disagrees with the readable date, so the date is used
        "ts_ms": _to_ms(pd.to_datetime(raw["trans_date_trans_time"], utc=True, errors="coerce")),
        "amount": raw["amt"],
        "currency": cfg["currency"],
        # every merchant name here starts with "fraud_", honest ones too: a naming quirk, not a label
        "merchant_id": raw["merchant"].str.removeprefix("fraud_"),
        "merchant_category_code": raw["category"].map(cfg["mcc_map"]),
        "geo_lat": raw["merch_lat"],
        "geo_lon": raw["merch_long"],
        "is_fraud": raw["is_fraud"],
    })


def load_ieee_cis(raw_dir: Path, cfg: dict, salt: str) -> pd.DataFrame:
    tx_file, id_file = cfg["inputs"]
    patterns = [re.compile(p) for p in cfg["offline_only_columns"]]
    need = {"TransactionID", "TransactionDT", "TransactionAmt", "isFraud", "card1", "addr1", "D1"}

    def wanted(c):
        return c in need or any(p.fullmatch(c) for p in patterns)

    raw = pd.read_csv(raw_dir / tx_file, usecols=wanted)
    ident = pd.read_csv(raw_dir / id_file, usecols=wanted)
    raw = raw.merge(ident, on="TransactionID", how="left", validate="one_to_one")

    # No customer id exists. Proxy: card1 + addr1 + day the card was first used (day - D1).
    first_day = (raw["TransactionDT"] // 86400) - raw["D1"]
    proxy = (raw["card1"].astype("string").fillna("na") + "|" + raw["addr1"].astype("string").fillna("na")
             + "|" + first_day.astype("string").fillna("na"))
    proxy = proxy.where(raw["card1"].notna())
    origin = pd.Timestamp(cfg["reference_date"])
    out = pd.DataFrame({
        "transaction_id": raw["TransactionID"].astype("string").map(make_uuid, na_action="ignore"),
        "card_token": hash_cards(proxy, salt),
        "ts_ms": _to_ms(origin + pd.to_timedelta(raw["TransactionDT"], unit="s")),
        "amount": raw["TransactionAmt"],
        "currency": cfg["currency"],
        "merchant_id": None,
        "merchant_category_code": None,
        "geo_lat": np.nan,
        "geo_lon": np.nan,
        "is_fraud": raw["isFraud"],
    })
    extra = raw[[c for c in raw.columns if any(p.fullmatch(c) for p in patterns)]]
    return pd.concat([out, extra.add_prefix("offline_")], axis=1)


LOADERS = {"sparkov": load_sparkov, "ieee_cis": load_ieee_cis}


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Drop unusable rows, count each reason, sort by time."""
    report = {"rows_raw": len(df)}
    rules = {
        "missing_id_card_or_time": lambda d: d[["transaction_id", "card_token", "ts_ms"]].isna().any(axis=1),
        "bad_amount": lambda d: ~(np.isfinite(d["amount"]) & (d["amount"] > 0)),
        "bad_label": lambda d: ~d["is_fraud"].isin([0, 1]),
        "duplicate_transaction_id": lambda d: d.duplicated("transaction_id"),
    }
    for name, rule in rules.items():
        bad = rule(df)
        report[f"dropped_{name}"] = int(bad.sum())
        df = df[~bad]
    df = df.astype({"ts_ms": "int64", "is_fraud": "int8", "amount": "float64"})
    df = df.sort_values(["ts_ms", "transaction_id"], kind="stable").reset_index(drop=True)
    report["rows_clean"] = len(df)
    return df, report
