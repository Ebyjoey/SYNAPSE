"""Reproducible synthetic banking transactions.

Labels come from the injection process below, so they describe *this simulator*, not real fraud.
To avoid a trivially separable problem the data contains legitimate travel, large purchases and
new devices, subtle fraud that looks ordinary, and a small rate of label noise.
"""

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd

CITIES = {
    "Mumbai": (19.08, 72.88), "Delhi": (28.61, 77.21), "Bengaluru": (12.97, 77.59),
    "Chennai": (13.08, 80.27), "Kolkata": (22.57, 88.36), "Hyderabad": (17.39, 78.49),
    "Pune": (18.52, 73.86), "Jaipur": (26.91, 75.79), "Dubai": (25.20, 55.27),
    "London": (51.51, -0.13), "Singapore": (1.35, 103.82),
}  # fmt: skip
HOME = list(CITIES)[:8]
CATEGORIES = ["grocery", "dining", "fuel", "utilities", "retail", "travel", "electronics", "crypto"]
NORMAL_P = [0.27, 0.2, 0.12, 0.1, 0.19, 0.06, 0.05, 0.01]
FIRST = "Aarav Diya Vivaan Ananya Kabir Isha Rohan Meera Arjun Sara Neil Tara".split()
LAST = "Sharma Iyer Khan Reddy Das Patel Nair Gupta Singh Bose".split()


def generate(n_customers: int = 200, n_normal: int = 12000, n_episodes: int = 260, seed: int = 42):
    rng = np.random.default_rng(seed)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    span = 90 * 24 * 60
    customers = [
        {
            "id": f"C{i:04d}",
            "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "home_city": str(rng.choice(HOME)),
            "segment": str(rng.choice(["retail", "premium", "business"], p=[0.7, 0.2, 0.1])),
            "typical_amount": round(float(rng.lognormal(3.8, 0.6)), 2),
        }
        for i in range(n_customers)
    ]
    rows = []

    def add(c, minute, amount, city, category, device, label, pattern):
        lat, lon = CITIES[city]
        rows.append(
            {
                "customer_id": c["id"],
                "timestamp": start + timedelta(minutes=float(minute)),
                "amount": round(float(max(amount, 1)), 2),
                "city": city,
                "lat": lat + rng.normal(0, 0.05),
                "lon": lon + rng.normal(0, 0.05),
                "category": category,
                "device_id": device,
                "label": label,
                "pattern": pattern,
            }
        )

    def minute_of_day():
        day = rng.integers(0, 90)
        hour = np.clip(rng.normal(14, 4), 0, 23) if rng.random() > 0.06 else rng.integers(0, 6)
        return day * 1440 + hour * 60 + rng.integers(0, 60)

    for _ in range(n_normal):
        c = customers[rng.integers(n_customers)]
        city = c["home_city"] if rng.random() > 0.04 else str(rng.choice(list(CITIES)))
        amount = c["typical_amount"] * rng.lognormal(0, 0.55)
        if rng.random() < 0.015:  # legitimate big purchase
            amount *= rng.uniform(4, 15)
        device = f"{c['id']}-d1" if rng.random() > 0.03 else f"{c['id']}-n{rng.integers(1e6)}"
        add(c, minute_of_day(), amount, city, str(rng.choice(CATEGORIES, p=NORMAL_P)), device, 0, "normal")

    patterns = ["velocity_burst", "account_takeover", "geo_jump", "subtle"]
    for _ in range(n_episodes):
        c = customers[rng.integers(n_customers)]
        p = str(rng.choice(patterns, p=[0.25, 0.3, 0.2, 0.25]))
        t = float(rng.integers(0, span - 120))
        fresh = f"{c['id']}-x{rng.integers(1e6)}"
        known = f"{c['id']}-d1"
        base = c["typical_amount"]
        risky = str(rng.choice(["electronics", "crypto", "retail"]))
        if p == "velocity_burst":
            for k in range(rng.integers(3, 7)):
                add(c, t + k * rng.integers(1, 6), base * rng.uniform(0.8, 3), c["home_city"], risky, fresh, 1, p)
        elif p == "account_takeover":
            add(c, t, base * rng.uniform(5, 25), str(rng.choice(list(CITIES))), risky, fresh, 1, p)
        elif p == "geo_jump":
            add(c, t, base * rng.uniform(0.5, 1.5), c["home_city"], "grocery", known, 0, "normal")
            far = str(rng.choice(["Dubai", "London", "Singapore"]))
            add(c, t + rng.integers(15, 90), base * rng.uniform(1.5, 8), far, risky, fresh, 1, p)
        else:
            device = fresh if rng.random() < 0.4 else known
            add(c, t, base * rng.uniform(1.2, 3.5), c["home_city"], risky, device, 1, p)

    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    flip = rng.random(len(df)) < 0.004  # label noise
    df.loc[flip, "label"] = 1 - df.loc[flip, "label"]
    df.insert(0, "id", [f"T{i:07d}" for i in range(len(df))])
    # Temporal split: train ML on the past, train PPO on validation, report on the latest data.
    n = len(df)
    df["split"] = np.where(np.arange(n) < 0.6 * n, "train", np.where(np.arange(n) < 0.8 * n, "val", "test"))
    return pd.DataFrame(customers), df
