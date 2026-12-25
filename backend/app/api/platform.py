"""Analytics, RL lab, evaluation, audit, policies, notifications and health."""

import json
import re

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import func, select, text, update

from app.api.deps import DB, Me, ok, require, row
from app.config import get_settings
from app.database import repositories as repo
from app.database.models import AuditLog, Investigation, Notification, RLRun, Transaction
from app.rag.store import get_store
from app.schemas.api import PolicyIn, Train
from app.services import events, jobs

router = APIRouter()


def read_json(path):
    return json.loads(path.read_text()) if path.exists() else None


@router.get("/health", tags=["health"])
def health():
    return ok({"status": "ok"})


@router.get("/ready", tags=["health"])
def ready(db: DB, response: Response):
    s = get_settings()
    checks = {
        "database": bool(db.execute(text("select 1")).scalar()),
        "ml_model": (s.models_dir / "ml" / "risk_engine.joblib").exists(),
        "rl_model": (s.models_dir / "rl" / "ppo_investigator.zip").exists(),
    }
    if not all(checks.values()):
        response.status_code = 503
    return ok({"ready": all(checks.values()), **checks})


@router.get("/analytics/overview", tags=["analytics"])
def overview(db: DB, user: Me):
    count = lambda *where: db.scalar(select(func.count(Transaction.id)).where(*where))  # noqa: E731
    active = db.scalar(select(func.count(Investigation.id)).where(Investigation.status != "CLOSED"))
    by_status = dict(db.execute(select(Investigation.status, func.count()).group_by(Investigation.status)).all())
    recent, _ = repo.paginate(db, repo.transactions(), 1, 40)
    high_share = sum(r[0].risk_level == "HIGH" for r in recent) / max(len(recent), 1)
    mine = select(func.count(Investigation.id)).where(
        Investigation.assignee_id == user.id, Investigation.status.in_(["ASSIGNED", "INVESTIGATING", "REJECTED"])
    )
    run = db.scalar(select(RLRun).order_by(RLRun.id.desc()))
    return ok({
        "total_transactions": count(), "suspicious": count(Transaction.risk_level != "LOW"),
        "system_risk": "HIGH" if high_share > 0.1 else "ELEVATED" if high_share > 0.03 else "NORMAL",
        "recent_high_share": round(high_share, 3), "active_investigations": active, "by_status": by_status,
        "my_pending": db.scalar(mine),
        "rl_status": run.status if run else "DONE (offline training)",
        "llm_mode": "claude" if get_settings().use_claude else "mock",
        "activity": [{"id": t.id, "customer": c.name, "amount": t.amount, "city": t.city, "risk_score": t.risk_score, "risk_level": t.risk_level} for t, c, *_ in recent[:12]],
    })  # fmt: skip


@router.get("/analytics/performance", tags=["analytics"])
def performance(user: Me):
    s = get_settings()
    return ok({
        "evaluation": read_json(s.data_dir / "evaluation" / "results.json"),
        "ml": read_json(s.models_dir / "ml" / "metadata.json"),
    })  # fmt: skip


@router.get("/rl/metrics", tags=["rl"])
def rl_metrics(db: DB, user: Me):
    runs = db.scalars(select(RLRun).order_by(RLRun.id.desc()).limit(5)).all()
    return ok(
        {
            "training": read_json(get_settings().models_dir / "rl" / "training_metrics.json"),
            "runs": [row(r, "metrics") for r in runs],
        }
    )


@router.post("/rl/train", status_code=202, tags=["rl"], dependencies=[require("ADMIN")])
def rl_train(body: Train, db: DB, user: Me):
    if db.scalar(select(RLRun).where(RLRun.status == "RUNNING")):
        raise HTTPException(409, "Training is already running")
    run = RLRun(timesteps=body.timesteps)
    db.add(run)
    events.audit(db, user.email, "RL_TRAINING_STARTED", timesteps=body.timesteps)
    db.commit()
    jobs.rl_pool.submit(jobs.run_training, run.id, body.timesteps)
    return ok(row(run))


@router.get("/audit", tags=["governance"], dependencies=[require("ADMIN", "REVIEWER")])
def audit_log(db: DB, q: str = "", page: int = Query(1, ge=1), size: int = Query(25, ge=1, le=100)):
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if q:
        stmt = stmt.where(AuditLog.action.icontains(q, autoescape=True) | AuditLog.actor.icontains(q, autoescape=True))
    rows, total = repo.paginate(db, stmt, page, size)
    return ok([row(r[0]) for r in rows], total=total, page=page, size=size)


@router.get("/policies", tags=["policies"])
def policies(user: Me):
    folder = get_settings().data_dir / "policies"
    return ok([{"name": p.stem, "content": p.read_text()} for p in sorted(folder.glob("*.md"))])


@router.put("/policies/{name}", tags=["policies"], dependencies=[require("ADMIN")])
def put_policy(name: str, body: PolicyIn, db: DB, user: Me):
    if not re.fullmatch(r"[a-z_]{3,50}", name):
        raise HTTPException(422, "Policy names use lowercase letters and underscores")
    if "\n## " not in body.content:
        raise HTTPException(422, "A policy needs at least one '## ' section")
    (get_settings().data_dir / "policies" / f"{name}.md").write_text(body.content)
    get_store.cache_clear()
    events.audit(db, user.email, "POLICY_UPDATED", policy=name)
    db.commit()
    return ok({"name": name, "chunks": len(get_store().chunks)})


@router.get("/notifications", tags=["notifications"])
def notifications(db: DB, user: Me):
    mine = select(Notification).where(Notification.user_id == user.id)
    unread = db.scalar(select(func.count()).select_from(mine.where(Notification.read.is_(False)).subquery()))
    return ok([row(n) for n in db.scalars(mine.order_by(Notification.id.desc()).limit(30))], unread=unread)


@router.post("/notifications/read", tags=["notifications"])
def mark_read(db: DB, user: Me):
    db.execute(update(Notification).where(Notification.user_id == user.id).values(read=True))
    db.commit()
    return ok({"unread": 0})
