"""Query layer: keeps SQL out of the routes."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database.models import Customer, Investigation, Transaction, User


def paginate(db: Session, stmt, page: int, size: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    return db.execute(stmt.limit(size).offset((page - 1) * size)).all(), total


def transactions(q: str = "", level: str = "", customer_id: str = ""):
    stmt = (
        select(Transaction, Customer, Investigation.status, Investigation.id)
        .join(Customer, Customer.id == Transaction.customer_id)
        .outerjoin(Investigation, Investigation.transaction_id == Transaction.id)
        .order_by(Transaction.timestamp.desc(), Transaction.id.desc())
    )
    if q:
        stmt = stmt.where(
            or_(*(col.icontains(q, autoescape=True) for col in (Transaction.id, Customer.name, Customer.id, Transaction.city)))
        )
    if level:
        stmt = stmt.where(Transaction.risk_level == level)
    if customer_id:
        stmt = stmt.where(Transaction.customer_id == customer_id)
    return stmt


def investigations(user: User, status: str = "", priority: str = "", q: str = "", mine: bool = False):
    stmt = (
        select(Investigation, Transaction, Customer.name, User.name)
        .join(Transaction, Transaction.id == Investigation.transaction_id)
        .join(Customer, Customer.id == Transaction.customer_id)
        .outerjoin(User, User.id == Investigation.assignee_id)
        .order_by(Transaction.risk_score.desc(), Investigation.id)
    )
    # Analysts only ever see their own cases.
    if user.role == "ANALYST" or mine:
        stmt = stmt.where(Investigation.assignee_id == user.id)
    if status:
        stmt = stmt.where(Investigation.status == status)
    if priority:
        stmt = stmt.where(Investigation.priority == priority)
    if q:
        stmt = stmt.where(or_(Transaction.id.icontains(q, autoescape=True), Customer.name.icontains(q, autoescape=True)))
    return stmt
