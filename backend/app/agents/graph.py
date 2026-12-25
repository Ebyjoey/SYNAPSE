"""LangGraph workflow: investigator -> risk engine -> RL -> policy retrieval -> report -> governance."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents import governance
from app.agents.tools import ToolBox
from app.config import get_settings
from app.llm import client as llm


class State(TypedDict, total=False):
    transaction_id: str
    transaction: dict
    history: dict
    risk: dict
    anomaly: dict
    rl: dict
    policy: dict
    report: dict
    usage: dict
    governance: dict


def build(toolbox: ToolBox):
    def gather(s: State):
        args = {"transaction_id": s["transaction_id"]}
        return {
            "transaction": toolbox.call("investigator", "get_transaction_details", args),
            "history": toolbox.call("investigator", "get_customer_history", args),
        }

    def risk(s: State):
        args = {"transaction_id": s["transaction_id"]}
        return {
            "risk": toolbox.call("risk_engine", "calculate_risk_score", args),
            "anomaly": toolbox.call("risk_engine", "run_anomaly_detection", args),
        }

    def rl(s: State):
        return {"rl": toolbox.call("rl_agent", "get_rl_recommendation", {"transaction_id": s["transaction_id"]})}

    def retrieve(s: State):
        f = s["risk"]["top_factors"]
        words = {
            "count_1h": "velocity many transactions in one hour", "count_24h": "velocity",
            "speed_kmh": "impossible travel distance", "km_from_prev": "geographic anomaly",
            "km_from_home": "far from home city account takeover", "new_device": "new device customer verification",
            "amount_z": "unusual amount", "amount_ratio": "unusual amount", "amount_log": "large amount",
        }  # fmt: skip
        signals = " ".join(words.get(x["feature"], "") for x in f if x["impact"] > 0)
        query = f"{s['risk']['risk_level']} risk investigation escalation {signals}"
        return {"policy": toolbox.call("investigator", "retrieve_financial_policy", {"query": query})}

    def report(s: State):
        evidence = {k: s[k] for k in ("transaction", "history", "risk", "anomaly", "rl", "policy")}
        writer = llm.claude_report if get_settings().use_claude else llm.mock_report
        result, usage = writer(evidence)
        toolbox.record("investigator", "generate_investigation_report", {}, result.model_dump())
        return {"report": result.model_dump(), "usage": usage}

    def govern(s: State):
        verdict = governance.review(
            s["transaction"]["amount"], s["risk"]["risk_score"], s["rl"]["action"], s["report"], set(toolbox.retrieved)
        )
        toolbox.record("governance", "validate_and_apply_rules", {}, verdict)
        return {"governance": verdict}

    g = StateGraph(State)
    steps = [
        ("gather", gather),
        ("risk_engine", risk),
        ("rl_agent", rl),
        ("retrieve", retrieve),
        ("write_report", report),
        ("govern", govern),
    ]
    previous = START
    for name, fn in steps:
        g.add_node(name, fn)
        g.add_edge(previous, name)
        previous = name
    g.add_edge(previous, END)
    return g.compile()


def investigate(db, transaction_id: str) -> tuple[dict, list[dict]]:
    toolbox = ToolBox(db)
    state = build(toolbox).invoke({"transaction_id": transaction_id})
    result = {
        "llm_mode": "claude" if get_settings().use_claude else "mock",
        "model": get_settings().anthropic_model if get_settings().use_claude else None,
        **{k: state[k] for k in ("report", "governance", "rl", "risk", "anomaly", "policy", "usage")},
    }
    return result, toolbox.trace
