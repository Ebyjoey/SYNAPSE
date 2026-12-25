from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.db import Base


def now() -> datetime:
    return datetime.now(UTC)


def pk() -> Mapped[int]:
    return mapped_column(Integer, primary_key=True)


def stamp() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = pk()
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), default="ANALYST")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = stamp()


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    home_city: Mapped[str] = mapped_column(String(60))
    segment: Mapped[str] = mapped_column(String(20))
    typical_amount: Mapped[float] = mapped_column(Float)


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    amount: Mapped[float] = mapped_column(Float)
    city: Mapped[str] = mapped_column(String(60))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(30))
    device_id: Mapped[str] = mapped_column(String(30))
    features: Mapped[dict] = mapped_column(JSON)
    anomaly_score: Mapped[float] = mapped_column(Float, default=0)
    risk_score: Mapped[float] = mapped_column(Float, default=0, index=True)
    risk_level: Mapped[str] = mapped_column(String(10), default="LOW", index=True)
    split: Mapped[str] = mapped_column(String(8), default="live")


class Investigation(Base):
    __tablename__ = "investigations"
    id: Mapped[int] = pk()
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="NEW", index=True)
    priority: Mapped[str] = mapped_column(String(10), default="MEDIUM", index=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    report: Mapped[dict | None] = mapped_column(JSON)
    ai_state: Mapped[str] = mapped_column(String(10), default="IDLE")
    requires_human: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = stamp()
    updated_at: Mapped[datetime] = stamp()


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[int] = pk()
    investigation_id: Mapped[int] = mapped_column(ForeignKey("investigations.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(10), default="NOTE")  # NOTE | EVIDENCE | REVIEW
    created_at: Mapped[datetime] = stamp()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = pk()
    investigation_id: Mapped[int | None] = mapped_column(ForeignKey("investigations.id"), index=True)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = stamp()


class AgentTrace(Base):
    __tablename__ = "agent_traces"
    id: Mapped[int] = pk()
    investigation_id: Mapped[int | None] = mapped_column(ForeignKey("investigations.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(12))
    llm_mode: Mapped[str] = mapped_column(String(10))
    steps: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = stamp()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = pk()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    investigation_id: Mapped[int | None] = mapped_column(ForeignKey("investigations.id"))
    message: Mapped[str] = mapped_column(String(300))
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = stamp()


class RLRun(Base):
    __tablename__ = "rl_runs"
    id: Mapped[int] = pk()
    status: Mapped[str] = mapped_column(String(10), default="RUNNING")
    timesteps: Mapped[int] = mapped_column(Integer)
    metrics: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = stamp()
