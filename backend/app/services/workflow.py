"""Investigation lifecycle: the only place where statuses change."""

from datetime import timedelta

from sqlalchemy.orm import Session

from app.database.models import Investigation, Transaction, User, now
from app.services import events

TRANSITIONS = {
    "NEW": {"ASSIGNED"},
    "ASSIGNED": {"INVESTIGATING"},
    "INVESTIGATING": {"PENDING_REVIEW", "ESCALATED", "CLOSED"},
    "PENDING_REVIEW": {"APPROVED", "REJECTED", "ESCALATED"},
    "ESCALATED": {"APPROVED", "REJECTED"},
    "APPROVED": {"CLOSED"},
    "REJECTED": {"INVESTIGATING", "CLOSED"},
    "CLOSED": set(),
}
SLA_HOURS = {"HIGH": 24, "MEDIUM": 72, "LOW": 168}


class WorkflowError(Exception):
    pass


def create(db: Session, txn: Transaction, actor: str) -> Investigation:
    priority = txn.risk_level
    inv = Investigation(transaction_id=txn.id, priority=priority, due_at=now() + timedelta(hours=SLA_HOURS[priority]))
    db.add(inv)
    db.flush()
    events.audit(db, actor, "INVESTIGATION_CREATED", inv.id, transaction_id=txn.id, priority=priority)
    return inv


def transition(db: Session, inv: Investigation, target: str, actor: str, **detail) -> None:
    if target not in TRANSITIONS[inv.status]:
        raise WorkflowError(f"Cannot move investigation from {inv.status} to {target}")
    if target == "CLOSED" and inv.status == "INVESTIGATING":
        if inv.report is None:
            raise WorkflowError("Run the AI investigation before closing the case")
        if inv.requires_human:
            raise WorkflowError("Governance requires a reviewer decision before this case can close")
    previous, inv.status, inv.updated_at = inv.status, target, now()
    events.audit(db, actor, "STATUS_CHANGED", inv.id, previous=previous, new=target, **detail)
    if target == "ESCALATED":
        events.notify(db, events.users_with_role(db, "REVIEWER"), f"Case #{inv.id} was escalated", inv.id)
    elif target == "PENDING_REVIEW":
        events.notify(db, events.users_with_role(db, "REVIEWER"), f"Case #{inv.id} is awaiting review", inv.id)
    elif target in ("APPROVED", "REJECTED"):
        events.notify(db, [inv.assignee_id], f"Case #{inv.id} was {target.lower()}", inv.id)
    elif target == "CLOSED":
        events.notify(db, [inv.assignee_id], f"Case #{inv.id} investigation completed", inv.id)


def assign(db: Session, inv: Investigation, assignee: User, actor: str) -> None:
    if inv.status not in ("NEW", "ASSIGNED", "INVESTIGATING", "REJECTED"):
        raise WorkflowError(f"Cannot reassign a case in status {inv.status}")
    if assignee.role != "ANALYST" or not assignee.is_active:
        raise WorkflowError("Cases can only be assigned to active analysts")
    inv.assignee_id, inv.updated_at = assignee.id, now()
    if inv.status == "NEW":
        transition(db, inv, "ASSIGNED", actor)
    events.audit(db, actor, "ASSIGNED", inv.id, assignee=assignee.name)
    events.notify(db, [assignee.id], f"Case #{inv.id} was assigned to you", inv.id)
