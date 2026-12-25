"""Load the synthetic dataset into the database and create demo users and cases."""

import logging

import pandas as pd
from sqlalchemy import func, select

from app.config import get_settings
from app.database.db import SessionLocal
from app.database.models import Customer, Transaction, User
from app.ml import engine
from app.ml.features import FEATURES
from app.services import security, workflow

log = logging.getLogger("synapse.seed")
DEMO_USERS = [
    ("admin@synapse.dev", "Asha Admin", "ADMIN"),
    ("analyst@synapse.dev", "Ravi Analyst", "ANALYST"),
    ("analyst2@synapse.dev", "Meera Analyst", "ANALYST"),
    ("reviewer@synapse.dev", "Neil Reviewer", "REVIEWER"),
]


def load_dataset() -> pd.DataFrame:
    path = get_settings().data_dir / "synthetic" / "transactions.csv"
    df = pd.read_csv(path, parse_dates=["timestamp"])
    return df.join(engine.score(df))


def seed() -> None:
    settings = get_settings()
    with SessionLocal() as db:
        if db.scalar(select(func.count(Transaction.id))):
            return
        customers = pd.read_csv(settings.data_dir / "synthetic" / "customers.csv")
        db.add_all(Customer(**r) for r in customers.to_dict("records"))
        db.flush()
        df = load_dataset()
        cols = ["id", "customer_id", "amount", "city", "lat", "lon", "category", "device_id", "split"]
        for r in df.to_dict("records"):
            db.add(
                Transaction(
                    **{c: r[c] for c in cols},
                    timestamp=r["timestamp"].to_pydatetime(),
                    features={f: float(r[f]) for f in FEATURES},
                    anomaly_score=float(r["anomaly_score"]),
                    risk_score=float(r["risk_score"]),
                    risk_level=engine.risk_level(r["risk_score"]),
                )
            )
        db.flush()
        if settings.seed_demo:
            users = [
                User(email=e, name=n, role=role, password_hash=security.hash_password(settings.demo_password))
                for e, n, role in DEMO_USERS
            ]
            db.add_all(users)
            db.flush()
            # Open cases for the riskiest transactions in the held-out window.
            top = db.scalars(
                select(Transaction).where(Transaction.split == "test").order_by(Transaction.risk_score.desc()).limit(24)
            ).all()
            for i, txn in enumerate(top):
                inv = workflow.create(db, txn, "system")
                if i % 3 != 2:
                    workflow.assign(db, inv, users[1 + i % 2], "system")
        db.commit()
        log.info("seeded %d transactions", len(df))
