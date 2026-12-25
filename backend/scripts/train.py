"""Reproducible pipeline: python scripts/train.py [--timesteps N]"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.ml import engine  # noqa: E402
from app.ml.features import add_features  # noqa: E402
from app.rl import train as rl  # noqa: E402
from app.simulation.generator import generate  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--timesteps", type=int, default=150_000)
args = p.parse_args()

customers, df = generate()
df = add_features(customers, df)
out = get_settings().data_dir / "synthetic"
out.mkdir(parents=True, exist_ok=True)
customers.to_csv(out / "customers.csv", index=False)
df.to_csv(out / "transactions.csv", index=False)
print("rows", len(df), "fraud rate", round(df.label.mean(), 4))
print("ml", engine.train(df))
df = df.join(engine.score(df))
cases = {s: df[df.split == s].to_dict("records") for s in ("val", "test")}
m = rl.train(cases["val"], cases["test"], args.timesteps)
for k in ("untrained", "trained", "threshold_rule", "approve_all"):
    print(k, m[k])
