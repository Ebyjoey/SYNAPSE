"""The callable tools shared by the LangGraph workflow and Claude's tool-use loop."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Customer, Transaction
from app.ml import engine
from app.rag.store import get_store
from app.rl import train as rl


class ToolBox:
    def __init__(self, db: Session):
        self.db = db
        self.trace: list[dict] = []
        self.retrieved: dict[str, dict] = {}

    def record(self, agent: str, tool: str, args: dict, result) -> None:
        self.trace.append({"step": len(self.trace) + 1, "agent": agent, "tool": tool, "args": args, "result": result})

    def _txn(self, transaction_id: str) -> Transaction:
        txn = self.db.get(Transaction, transaction_id)
        if not txn:
            raise ValueError(f"Unknown transaction {transaction_id}")
        return txn

    def get_transaction_details(self, transaction_id: str) -> dict:
        t = self._txn(transaction_id)
        c = self.db.get(Customer, t.customer_id)
        return {
            "id": t.id, "customer_id": c.id, "customer": c.name, "home_city": c.home_city,
            "segment": c.segment, "amount": t.amount, "city": t.city, "category": t.category,
            "device_id": t.device_id, "timestamp": t.timestamp.isoformat(),
        }  # fmt: skip

    def get_customer_history(self, transaction_id: str, limit: int = 8) -> dict:
        """Only transactions that happened before the one under investigation."""
        t = self._txn(transaction_id)
        rows = self.db.scalars(
            select(Transaction)
            .where(Transaction.customer_id == t.customer_id, Transaction.timestamp < t.timestamp)
            .order_by(Transaction.timestamp.desc())
        ).all()
        amounts = [r.amount for r in rows]
        return {
            "prior_transactions": len(rows),
            "average_amount": round(sum(amounts) / len(amounts), 2) if amounts else None,
            "known_cities": sorted({r.city for r in rows}),
            "recent": [
                {"id": r.id, "amount": r.amount, "city": r.city, "category": r.category, "timestamp": r.timestamp.isoformat()}
                for r in rows[: max(1, min(limit, 25))]
            ],
        }

    def calculate_risk_score(self, transaction_id: str) -> dict:
        t = self._txn(transaction_id)
        return {
            "risk_score": round(t.risk_score, 1),
            "risk_level": t.risk_level,
            "top_factors": engine.explain(t.features),
        }

    def run_anomaly_detection(self, transaction_id: str) -> dict:
        t = self._txn(transaction_id)
        return {"isolation_forest_anomaly_score": round(t.anomaly_score, 3), "scale": "0 (typical) to 1 (most unusual)"}

    def retrieve_financial_policy(self, query: str) -> dict:
        hits = get_store().search(query)
        self.retrieved.update({h["id"]: h for h in hits})
        return {"sufficient_evidence": bool(hits), "passages": hits, "embedding_backend": get_store().embed.name}

    def get_rl_recommendation(self, transaction_id: str) -> dict:
        t = self._txn(transaction_id)
        frame = {**t.features, "anomaly_score": t.anomaly_score, "risk_score": t.risk_score}
        import pandas as pd

        frame["xgb_prob"] = float(engine.load()["xgb"].predict_proba(pd.DataFrame([t.features])[engine.FEATURES])[0, 1])
        return rl.recommend(frame)

    def call(self, agent: str, name: str, args: dict):
        allowed = {
            "get_transaction_details", "get_customer_history", "calculate_risk_score",
            "run_anomaly_detection", "retrieve_financial_policy", "get_rl_recommendation",
        }  # fmt: skip
        if name not in allowed:
            raise ValueError(f"Unknown tool {name}")
        result = getattr(self, name)(**args)
        self.record(agent, name, args, result)
        return result
