from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.deps import DB, Me, get_case, ok, require, row
from app.database import repositories as repo
from app.database.models import AgentTrace, AuditLog, Comment, Investigation, Transaction, User
from app.schemas.api import Assign, CommentIn, CreateInvestigation, PriorityPatch, Review, StatusPatch
from app.services import events, workflow

router = APIRouter(prefix="/investigations", tags=["investigations"])


def view(inv, txn, customer_name, assignee) -> dict:
    return {
        **row(inv, "report"), "amount": txn.amount, "city": txn.city, "risk_score": txn.risk_score,
        "customer_name": customer_name, "assignee": assignee,
    }  # fmt: skip


def done(db, inv):
    db.commit()
    events.hub.publish({"type": "investigation", "id": inv.id})
    return ok(row(inv))


@router.get("")
def list_cases(db: DB, user: Me, status: str = "", priority: str = "", q: str = "", mine: bool = False,
               page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):  # fmt: skip
    rows, total = repo.paginate(db, repo.investigations(user, status, priority, q, mine), page, size)
    return ok([view(*r) for r in rows], total=total, page=page, size=size)


@router.post("", status_code=201, dependencies=[require("ADMIN", "ANALYST")])
def open_case(body: CreateInvestigation, db: DB, user: Me):
    txn = db.get(Transaction, body.transaction_id)
    if not txn:
        raise HTTPException(404, "Transaction not found")
    if db.scalar(select(Investigation).where(Investigation.transaction_id == txn.id)):
        raise HTTPException(409, "This transaction already has an investigation")
    inv = workflow.create(db, txn, user.email)
    if user.role == "ANALYST":
        workflow.assign(db, inv, user, user.email)
    return done(db, inv)


@router.get("/{investigation_id}")
def detail(investigation_id: int, db: DB, user: Me):
    inv = get_case(db, investigation_id, user)
    found = db.execute(repo.investigations(user).where(Investigation.id == inv.id)).first()
    names = dict(db.execute(select(User.id, User.name)).all())
    comments = db.scalars(select(Comment).where(Comment.investigation_id == inv.id).order_by(Comment.id)).all()
    timeline = db.scalars(select(AuditLog).where(AuditLog.investigation_id == inv.id).order_by(AuditLog.id)).all()
    trace = db.scalar(
        select(AgentTrace)
        .where(AgentTrace.investigation_id == inv.id, AgentTrace.kind == "investigate")
        .order_by(AgentTrace.id.desc())
    )
    return ok({
        **view(*found), "report": inv.report,
        "comments": [{**row(c), "author": names.get(c.user_id)} for c in comments],
        "timeline": [row(t) for t in timeline],
        "trace": trace.steps if trace else [],
    })  # fmt: skip


@router.patch("/{investigation_id}/status", dependencies=[require("ADMIN", "ANALYST")])
def set_status(investigation_id: int, body: StatusPatch, db: DB, user: Me):
    """Analyst decisions. APPROVED and REJECTED are only reachable through /review."""
    inv = get_case(db, investigation_id, user)
    if body.status in ("PENDING_REVIEW", "ESCALATED") and inv.report is None:
        raise HTTPException(409, "Run the AI investigation before submitting a decision")
    if inv.ai_state == "RUNNING":
        raise HTTPException(409, "Wait for the AI investigation to finish")
    workflow.transition(db, inv, body.status, user.email, note=body.note)
    return done(db, inv)


@router.patch("/{investigation_id}/priority", dependencies=[require("ADMIN")])
def set_priority(investigation_id: int, body: PriorityPatch, db: DB, user: Me):
    inv = get_case(db, investigation_id, user)
    events.audit(db, user.email, "PRIORITY_CHANGED", inv.id, previous=inv.priority, new=body.priority)
    inv.priority = body.priority
    return done(db, inv)


@router.post("/{investigation_id}/assign", dependencies=[require("ADMIN")])
def assign(investigation_id: int, body: Assign, db: DB, user: Me):
    inv = get_case(db, investigation_id, user)
    target = db.get(User, body.assignee_id)
    if not target:
        raise HTTPException(404, "User not found")
    workflow.assign(db, inv, target, user.email)
    return done(db, inv)


@router.post("/{investigation_id}/comments", status_code=201)
def comment(investigation_id: int, body: CommentIn, db: DB, user: Me):
    inv = get_case(db, investigation_id, user)
    if inv.status == "CLOSED":
        raise HTTPException(409, "Closed cases are read-only")
    db.add(Comment(investigation_id=inv.id, user_id=user.id, body=body.body, kind=body.kind))
    events.audit(db, user.email, "EVIDENCE_ADDED" if body.kind == "EVIDENCE" else "COMMENT_ADDED", inv.id)
    return done(db, inv)


@router.post("/{investigation_id}/review", dependencies=[require("REVIEWER", "ADMIN")])
def review(investigation_id: int, body: Review, db: DB, user: Me):
    inv = get_case(db, investigation_id, user)
    if inv.assignee_id == user.id:
        raise HTTPException(403, "You cannot review a case you investigated")
    workflow.transition(db, inv, body.decision, user.email, comment=body.comment)
    db.add(Comment(investigation_id=inv.id, user_id=user.id, body=body.comment, kind="REVIEW"))
    return done(db, inv)
