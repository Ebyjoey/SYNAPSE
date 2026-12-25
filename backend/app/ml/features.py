"""Causal feature engineering: every feature uses only the customer's earlier transactions."""

from math import asin, cos, radians, sin, sqrt

import numpy as np
import pandas as pd

FEATURES = [
    "amount_log", "amount_z", "amount_ratio", "count_1h", "count_24h", "sum_24h_ratio",
    "km_from_prev", "speed_kmh", "km_from_home", "is_night", "new_device", "new_category",
]  # fmt: skip


def haversine(a: float, b: float, c: float, d: float) -> float:
    a, b, c, d = map(radians, (a, b, c, d))
    return 12742 * asin(sqrt(sin((c - a) / 2) ** 2 + cos(a) * cos(c) * sin((d - b) / 2) ** 2))


def row_features(txn: dict, history: list[dict], home: tuple[float, float], typical: float) -> dict:
    """`history` is the customer's earlier transactions, oldest first."""
    amounts = [h["amount"] for h in history]
    mean = float(np.mean(amounts)) if amounts else typical
    std = float(np.std(amounts)) if len(amounts) > 2 else typical * 0.6
    median = float(np.median(amounts)) if amounts else typical
    age = [(txn["timestamp"] - h["timestamp"]).total_seconds() / 3600 for h in history]
    km = haversine(history[-1]["lat"], history[-1]["lon"], txn["lat"], txn["lon"]) if history else 0.0
    hours = max(age[-1], 1 / 60) if history else 1e6
    day = [h["amount"] for h, a in zip(history, age, strict=True) if a <= 24]
    return {
        "amount_log": float(np.log1p(txn["amount"])),
        "amount_z": float(np.clip((txn["amount"] - mean) / max(std, 1), -5, 30)),
        "amount_ratio": float(min(txn["amount"] / max(median, 1), 50)),
        "count_1h": sum(a <= 1 for a in age),
        "count_24h": len(day),
        "sum_24h_ratio": float(min((sum(day) + txn["amount"]) / max(median, 1), 100)),
        "km_from_prev": km,
        "speed_kmh": float(min(km / hours, 20000)),
        "km_from_home": haversine(*home, txn["lat"], txn["lon"]),
        "is_night": int(txn["timestamp"].hour < 6),
        "new_device": int(bool(history) and txn["device_id"] not in {h["device_id"] for h in history}),
        "new_category": int(bool(history) and txn["category"] not in {h["category"] for h in history}),
    }


def add_features(customers: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    from app.simulation.generator import CITIES

    info = customers.set_index("id").to_dict("index")
    history: dict[str, list[dict]] = {}
    out = []
    for txn in df.sort_values("timestamp").to_dict("records"):
        c = info[txn["customer_id"]]
        past = history.setdefault(txn["customer_id"], [])
        out.append({"id": txn["id"], **row_features(txn, past[-200:], CITIES[c["home_city"]], c["typical_amount"])})
        past.append(txn)
    return df.merge(pd.DataFrame(out), on="id")
