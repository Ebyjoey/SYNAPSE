"""Risk engine: Isolation Forest (unsupervised) + XGBoost and Random Forest (supervised)."""

import json

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import f1_score
from xgboost import XGBClassifier

from app.config import get_settings
from app.ml.features import FEATURES


def path():
    return get_settings().models_dir / "ml" / "risk_engine.joblib"


def risk_level(score: float) -> str:
    return "HIGH" if score >= 70 else "MEDIUM" if score >= 35 else "LOW"


def train(df: pd.DataFrame, seed: int = 42) -> dict:
    tr, val = df[df.split == "train"], df[df.split == "val"]
    iso = IsolationForest(n_estimators=200, random_state=seed).fit(tr[FEATURES])
    raw = -iso.score_samples(tr[FEATURES])
    xgb = XGBClassifier(
        n_estimators=250, max_depth=4, learning_rate=0.05, subsample=0.9,
        random_state=seed, n_jobs=1, eval_metric="aucpr",
    ).fit(tr[FEATURES], tr.label)  # fmt: skip
    rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=3, random_state=seed, n_jobs=1).fit(tr[FEATURES], tr.label)
    bundle = {"iso": iso, "xgb": xgb, "rf": rf, "iso_lo": float(raw.min()), "iso_hi": float(raw.max())}
    scored = score(df[df.split == "val"], bundle)
    grid = np.arange(5, 95, 1)
    bundle["threshold"] = float(max(grid, key=lambda t: f1_score(val.label, scored.risk_score >= t)))
    path().parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path())
    load.cache_clear()
    meta = {"threshold": bundle["threshold"], "seed": seed, "features": FEATURES, "train_rows": len(tr)}
    (path().parent / "metadata.json").write_text(json.dumps(meta, indent=2))
    return meta


class _Cache:
    value: dict | None = None

    def __call__(self) -> dict:
        if self.value is None:
            # Only load model files produced by scripts/train.py (joblib uses pickle).
            self.value = joblib.load(path())
        return self.value

    def cache_clear(self) -> None:
        self.value = None


load = _Cache()


def score(df: pd.DataFrame, bundle: dict | None = None) -> pd.DataFrame:
    b = bundle or load()
    x = df[FEATURES]
    anomaly = np.clip((-b["iso"].score_samples(x) - b["iso_lo"]) / (b["iso_hi"] - b["iso_lo"]), 0, 1)
    xgb = b["xgb"].predict_proba(x)[:, 1]
    rf = b["rf"].predict_proba(x)[:, 1]
    risk = 100 * (0.45 * xgb + 0.35 * rf + 0.20 * anomaly)
    return pd.DataFrame({"anomaly_score": anomaly, "xgb_prob": xgb, "rf_prob": rf, "risk_score": risk}, index=df.index)


def explain(features: dict, top: int = 4) -> list[dict]:
    """Per-feature contributions from XGBoost (SHAP values in log-odds)."""
    import xgboost

    booster = load()["xgb"].get_booster()
    matrix = xgboost.DMatrix(pd.DataFrame([features])[FEATURES])
    contrib = booster.predict(matrix, pred_contribs=True)[0][:-1]
    order = np.argsort(-np.abs(contrib))[:top]
    return [
        {"feature": FEATURES[i], "value": round(float(features[FEATURES[i]]), 2), "impact": round(float(contrib[i]), 3)}
        for i in order
    ]
