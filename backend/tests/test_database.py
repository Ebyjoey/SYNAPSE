import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.database.db import SessionLocal
from app.database.models import Investigation, Transaction, User, now


def test_seed_persisted(client):
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Transaction.id))) > 12_000
        assert db.scalar(select(User).where(User.email == "admin@synapse.dev")).password_hash.startswith("$2")


def test_one_investigation_per_transaction(client):
    with SessionLocal() as db:
        tid = db.scalar(select(Investigation.transaction_id))
        db.add(Investigation(transaction_id=tid, due_at=now()))
        with pytest.raises(IntegrityError):
            db.commit()
