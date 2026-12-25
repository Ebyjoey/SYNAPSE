"""Background jobs on a small thread pool. Celery/Redis is deliberately not used (see docs)."""

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.agents.graph import investigate
from app.database.db import SessionLocal
from app.database.models import AgentTrace, Investigation, RLRun
from app.services import events

log = logging.getLogger("synapse.jobs")
ai_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ai")
rl_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rl")


def run_investigation(investigation_id: int, user_id: int, actor: str) -> None:
    with SessionLocal() as db:
        inv = db.get(Investigation, investigation_id)
        try:
            result, trace = investigate(db, inv.transaction_id)
            inv.report, inv.ai_state = result, "DONE"
            inv.requires_human = result["governance"]["requires_human_approval"]
            db.add(
                AgentTrace(investigation_id=inv.id, user_id=user_id, kind="investigate", llm_mode=result["llm_mode"], steps=trace)
            )
            events.audit(
                db, f"agents({result['llm_mode']}) for {actor}", "AI_INVESTIGATION", inv.id,
                final_action=result["governance"]["final_action"], citations=result["governance"]["valid_citations"],
            )  # fmt: skip
        except Exception as exc:
            log.exception("investigation failed", extra={"investigation_id": investigation_id})
            db.rollback()
            inv = db.get(Investigation, investigation_id)
            inv.ai_state = "FAILED"
            events.audit(db, "system", "AI_FAILED", inv.id, error=type(exc).__name__)
        db.commit()
    events.hub.publish({"type": "investigation", "id": investigation_id})


def run_training(run_id: int, timesteps: int) -> None:
    from app.rl import train as rl
    from app.services.seed import load_dataset

    with SessionLocal() as db:
        run = db.get(RLRun, run_id)
        try:
            df = load_dataset()
            cases = {s: df[df.split == s].to_dict("records") for s in ("val", "test")}
            metrics = rl.train(cases["val"], cases["test"], timesteps)
            run.status, run.metrics = "DONE", {k: v for k, v in metrics.items() if k != "episodes"}
        except Exception:
            log.exception("training failed")
            run.status = "FAILED"
        db.commit()
    events.hub.publish({"type": "rl_run", "id": run_id})


def recover_interrupted() -> None:
    """Jobs do not survive a restart, so mark anything left running as failed."""
    with SessionLocal() as db:
        for inv in db.scalars(select(Investigation).where(Investigation.ai_state == "RUNNING")):
            inv.ai_state = "FAILED"
        for run in db.scalars(select(RLRun).where(RLRun.status == "RUNNING")):
            run.status = "FAILED"
        db.commit()
