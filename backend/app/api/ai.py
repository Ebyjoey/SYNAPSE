from fastapi import APIRouter, HTTPException
from sqlalchemy import select, update

from app.agents.tools import ToolBox
from app.api.deps import DB, Me, get_case, ok, require, row
from app.config import get_settings
from app.database.models import AgentTrace, Investigation
from app.llm import client as llm
from app.schemas.api import AIInvestigate, Chat
from app.services import events, jobs, workflow

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/investigate", status_code=202, dependencies=[require("ADMIN", "ANALYST")])
def start(body: AIInvestigate, db: DB, user: Me):
    inv = get_case(db, body.investigation_id, user)
    if inv.status not in ("ASSIGNED", "INVESTIGATING", "REJECTED"):
        raise HTTPException(409, f"AI investigation is not allowed in status {inv.status}; assign the case first")
    # Atomic claim so two clicks cannot start two runs.
    claimed = db.execute(
        update(Investigation).where(Investigation.id == inv.id, Investigation.ai_state != "RUNNING").values(ai_state="RUNNING")
    )
    if not claimed.rowcount:
        raise HTTPException(409, "An AI investigation is already running")
    db.refresh(inv)
    if inv.status != "INVESTIGATING":
        workflow.transition(db, inv, "INVESTIGATING", user.email)
    db.commit()
    jobs.ai_pool.submit(jobs.run_investigation, inv.id, user.id, user.email)
    return ok({"investigation_id": inv.id, "ai_state": "RUNNING"})


@router.post("/chat")
def chat(body: Chat, db: DB, user: Me):
    box = ToolBox(db)
    if body.transaction_id:
        try:
            box.get_transaction_details(body.transaction_id)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
    mode = "claude" if get_settings().use_claude else "mock"
    if mode == "claude":
        import anthropic

        try:
            answer = llm.claude_chat(box, body.question, body.transaction_id, [m.model_dump() for m in body.history])
        except anthropic.APIError as exc:
            raise HTTPException(502, "Claude API request failed; check the server configuration") from exc
    else:
        answer = llm.mock_chat(box, body.question, body.transaction_id)
    db.add(AgentTrace(user_id=user.id, kind="chat", llm_mode=mode, steps=box.trace))
    events.audit(db, user.email, "AI_CHAT", question=body.question[:300], llm_mode=mode)
    db.commit()
    return ok({"answer": answer, "llm_mode": mode, "trace": box.trace, "documents": list(box.retrieved.values())})


@router.get("/execution-trace")
def traces(db: DB, user: Me, investigation_id: int | None = None):
    stmt = select(AgentTrace).order_by(AgentTrace.id.desc()).limit(20)
    if investigation_id:
        get_case(db, investigation_id, user)
        stmt = stmt.where(AgentTrace.investigation_id == investigation_id)
    elif user.role == "ANALYST":
        stmt = stmt.where(AgentTrace.user_id == user.id)
    return ok([row(t) for t in db.scalars(stmt)])
