"""Load and enrich the food delivery dataset."""

from __future__ import annotations

import hashlib
import sqlite3

import pandas as pd

from config import CSV_PATH, SQLITE_PATH


def _hour_from_order_id(order_id: str) -> int:
    h = int(hashlib.md5(str(order_id).encode()).hexdigest(), 16)
    return 10 + (h % 11)


def _distance_bucket(km: float) -> str:
    if km < 3:
        return "0-3 km"
    if km < 6:
        return "3-6 km"
    if km < 10:
        return "6-10 km"
    return "10+ km"


def enrich_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    base = df.copy()
    base["hour_of_day"] = base["order_id"].apply(_hour_from_order_id)
    base["distance_bucket"] = base["distance_km"].apply(_distance_bucket)
    base["order_type"] = base["multiple_deliveries"].apply(
        lambda x: "Single" if int(x) == 0 else "Multi-stop"
    )
    base["prep_share_pct"] = (
        base["prep_time_min"] / base["delivery_time_min"].replace(0, pd.NA) * 100
    ).fillna(0)
    return base


def csv_to_sqlite() -> None:
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = enrich_dataframe(pd.read_csv(CSV_PATH))
    conn = sqlite3.connect(SQLITE_PATH)
    df.to_sql("orders", conn, if_exists="replace", index=False)
    conn.close()


def load_orders_from_sqlite() -> pd.DataFrame:
    conn = sqlite3.connect(SQLITE_PATH)
    df = pd.read_sql("SELECT * FROM orders", conn)
    conn.close()
    if "distance_bucket" in df.columns and df["distance_bucket"].dtype == object:
        pass
    return df


def get_dataframe(use_sqlite: bool = True) -> pd.DataFrame:
    if use_sqlite and SQLITE_PATH.exists():
        return load_orders_from_sqlite()
    return enrich_dataframe(pd.read_csv(CSV_PATH))


def apply_filters(
    df: pd.DataFrame,
    city: str | None,
    order_type: str | None,
    weather: str | None,
) -> pd.DataFrame:
    out = df
    if city and city != "All":
        out = out[out["city_type"] == city]
    if order_type and order_type != "All":
        out = out[out["order_type"] == order_type]
    if weather and weather != "All":
        out = out[out["weather_conditions"] == weather]
    return out.copy()
