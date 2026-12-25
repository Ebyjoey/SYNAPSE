"""Deterministic safety rules. The LLM and RL agent can raise severity but never lower the floor."""

ORDER = ["APPROVE_MONITOR", "FLAG", "ESCALATE"]


def rule_floor(amount: float, risk_score: float, rl_action: str) -> tuple[str, list[str]]:
    reasons = []
    if risk_score >= 85:
        reasons.append("risk score >= 85")
    if amount >= 10_000:
        reasons.append("amount >= 10000")
    if rl_action == "ESCALATE":
        reasons.append("RL policy recommends escalation")
    if reasons:
        return "ESCALATE", reasons
    if risk_score >= 35:
        return "FLAG", ["risk score >= 35"]
    return "APPROVE_MONITOR", []


def review(amount: float, risk_score: float, rl_action: str, report: dict, retrieved: set[str]) -> dict:
    floor, reasons = rule_floor(amount, risk_score, rl_action)
    proposed = max(report["recommendation"], rl_action, key=ORDER.index)
    final = max(floor, proposed, key=ORDER.index)
    valid = [c for c in report["policy_citations"] if c in retrieved]
    invalid = [c for c in report["policy_citations"] if c not in retrieved]
    insufficient = report["insufficient_evidence"] or not valid
    return {
        "final_action": final,
        "rule_floor": floor,
        "rule_reasons": reasons,
        "llm_overridden": ORDER.index(report["recommendation"]) < ORDER.index(final),
        "valid_citations": valid,
        "rejected_citations": invalid,
        "insufficient_evidence": insufficient,
        "requires_human_approval": final == "ESCALATE" or insufficient,
    }
