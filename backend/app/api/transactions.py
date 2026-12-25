import uuid

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.deps import DB, Me, ok, require, row
from app.database import repositories as repo
from app.database.models import Customer, Transaction, now
from app.ml import engine
from app.ml.features import row_features
from app.schemas.api import Simulate
from app.services import events, workflow
from app.simulation.generator import CATEGORIES, CITIES

router = APIRouter(tags=["transactions"])


def view(txn: Transaction, customer: Customer, status: str | None, inv_id: int | None) -> dict:
    return {
        **row(txn, "features", "split"),
        "customer_name": customer.name,
        "investigation_status": status,
        "investigation_id": inv_id,
    }


@router.get("/transactions")
def list_transactions(
    db: DB, user: Me, q: str = "", level: str = "", page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)
):
    rows, total = repo.paginate(db, repo.transactions(q, level), page, size)
    return ok([view(*r) for r in rows], total=total, page=page, size=size)


@router.get("/transactions/options")
def options(db: DB, user: Me):
    customers = db.scalars(select(Customer).order_by(Customer.id)).all()
    return ok({"customers": [row(c) for c in customers], "cities": list(CITIES), "categories": CATEGORIES})


@router.get("/transactions/{transaction_id}")
def get_transaction(transaction_id: str, db: DB, user: Me):
    found = db.execute(repo.transactions().where(Transaction.id == transaction_id)).first()
    if not found:
        raise HTTPException(404, "Transaction not found")
    return ok({**view(*found), "factors": engine.explain(found[0].features)})


@router.post("/transactions/simulate", status_code=201, dependencies=[require("ADMIN", "ANALYST")])
def simulate(body: Simulate, db: DB, user: Me):
    """Create a synthetic transaction, score it, and open a case if it is suspicious."""
    customer = db.get(Customer, body.customer_id)
    if not customer:
        raise HTTPException(404, "Customer not found")
    if body.city not in CITIES or body.category not in CATEGORIES:
        raise HTTPException(422, "Unknown city or category")
    past = db.scalars(
        select(Transaction).where(Transaction.customer_id == customer.id).order_by(Transaction.timestamp.desc()).limit(200)
    ).all()
    # The synthetic data lives in 2026, so new events are placed just after the latest one.
    latest = past[0].timestamp if past else now()
    stamp = max(now(), latest.replace(tzinfo=latest.tzinfo or now().tzinfo))
    history = [
        {"amount": t.amount, "lat": t.lat, "lon": t.lon, "category": t.category, "device_id": t.device_id,
         "timestamp": t.timestamp.replace(tzinfo=t.timestamp.tzinfo or stamp.tzinfo)}
        for t in reversed(past)
    ]  # fmt: skip
    lat, lon = CITIES[body.city]
    txn = {
        "amount": body.amount, "lat": lat, "lon": lon, "category": body.category, "timestamp": stamp,
        "device_id": f"{customer.id}-{uuid.uuid4().hex[:6]}" if body.new_device else f"{customer.id}-d1",
    }  # fmt: skip
    features = row_features(txn, history, CITIES[customer.home_city], customer.typical_amount)
    scores = engine.score(pd.DataFrame([features])).iloc[0]
    record = Transaction(
        id=f"S{uuid.uuid4().hex[:10].upper()}", customer_id=customer.id, city=body.city, features=features,
        anomaly_score=float(scores.anomaly_score), risk_score=float(scores.risk_score),
        risk_level=engine.risk_level(scores.risk_score), split="live", **txn,
    )  # fmt: skip
    db.add(record)
    db.flush()
    inv = None
    if record.risk_score >= engine.load()["threshold"]:
        inv = workflow.create(db, record, "detection")
        if user.role == "ANALYST":
            workflow.assign(db, inv, user, "detection")
    events.audit(db, user.email, "TRANSACTION_SIMULATED", inv.id if inv else None, transaction_id=record.id)
    db.commit()
    events.hub.publish({"type": "transaction", "id": record.id})
    return ok(view(record, customer, inv.status if inv else None, inv.id if inv else None))
