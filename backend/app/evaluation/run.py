"""Evaluate ML-only, LLM-based and hybrid approaches on the held-out (latest 20%) split.

Nothing here is hand-entered. Approaches needing Claude are marked "not run" without an API key.
    python scripts/evaluate.py [--llm-sample 60]
"""

import json

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score

from app.agents import governance
from app.config import get_settings
from app.llm import client as llm
from app.ml import engine
from app.rag.store import get_store
from app.rl import train as rl
from app.rl.env import ACTIONS, BUDGET, COST, EPISODE_LEN, observation

ANALYST_COST = {"APPROVE_MONITOR": 0, "FLAG": COST[1], "ESCALATE": COST[2]}


def classify(name: str, labels, preds, scores, costs, note: str) -> dict:
    tn, fp, fn, tp = confusion_matrix(labels, preds, labels=[0, 1]).ravel()
    return {
        "name": name, "status": "ok", "note": note, "n": len(labels),
        "precision": round(float(precision_score(labels, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(labels, preds, zero_division=0)), 4),
        "f1": round(float(f1_score(labels, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(labels, scores)), 4) if len(set(labels)) == 2 else None,
        "false_positive_rate": round(float(fp / max(fp + tn, 1)), 4),
        "false_negative_rate": round(float(fn / max(fn + tp, 1)), 4),
        "avg_investigation_cost": round(float(np.mean(costs)), 4),
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }  # fmt: skip


def ppo_actions(cases: list[dict]) -> list[int]:
    """Sequential decisions with the same budget accounting as the training environment."""
    model, out = rl.load_policy(), []
    budget = BUDGET
    for i, c in enumerate(cases):
        t = i % EPISODE_LEN
        budget = BUDGET if t == 0 else budget
        action = int(model.predict(observation(c, budget / BUDGET, 1 - t / EPISODE_LEN), deterministic=True)[0])
        action = action if COST[action] <= budget else 0
        budget -= COST[action]
        out.append(action)
    return out


def retrieval_eval(k: int = 3) -> dict:
    queries = json.loads((get_settings().data_dir / "evaluation" / "retrieval_queries.json").read_text())
    hit1 = hitk = mrr = prec = 0.0
    for q in queries:
        sources = [h["source"] for h in get_store().search(q["q"], k)]
        hit1 += bool(sources) and sources[0] == q["source"]
        hitk += q["source"] in sources
        mrr += 1 / (sources.index(q["source"]) + 1) if q["source"] in sources else 0
        prec += sources.count(q["source"]) / k
    n = len(queries)
    return {
        "backend": get_store().embed.name, "queries": n, "k": k, "hit_at_1": round(hit1 / n, 4),
        "hit_at_k": round(hitk / n, 4), "mrr": round(mrr / n, 4), "precision_at_k": round(prec / n, 4),
    }  # fmt: skip


def llm_eval(cases: list[dict], sample: int, evidence_for) -> tuple[list[dict], dict]:
    """Real Claude evaluation on a fraud-enriched sample (metrics are for that sample only)."""
    rng = np.random.default_rng(3)
    fraud = [c for c in cases if c["label"] == 1]
    legit = [c for c in cases if c["label"] == 0]
    k = min(sample // 3, len(fraud))
    chosen = [fraud[i] for i in rng.choice(len(fraud), k, replace=False)]
    chosen += [legit[i] for i in rng.choice(len(legit), sample - k, replace=False)]
    labels, only, hybrid, p_only, costs_only, costs_h, grounded, tokens = [], [], [], [], [], [], [], 0
    rl_acts = ppo_actions(chosen)
    for case, act in zip(chosen, rl_acts, strict=True):
        evidence, retrieved = evidence_for(case)
        # LLM-only sees no ML score or RL advice.
        bare = {**evidence, "risk": {"risk_score": "not provided", "top_factors": []}, "rl": "not provided"}
        a, usage_a = llm.claude_report(bare)
        b, usage_b = llm.claude_report(evidence)
        tokens += sum(usage_a.values()) + sum(usage_b.values())
        verdict = governance.review(case["amount"], case["risk_score"], ACTIONS[act], b.model_dump(), retrieved)
        labels.append(case["label"])
        only.append(a.recommendation != "APPROVE_MONITOR")
        p_only.append(a.suspicion_probability)
        costs_only.append(ANALYST_COST[a.recommendation])
        hybrid.append(verdict["final_action"] != "APPROVE_MONITOR")
        costs_h.append(ANALYST_COST[verdict["final_action"]])
        cites = b.policy_citations
        grounded.append(sum(c in retrieved for c in cites) / len(cites) if cites else 0)
    rows = [
        classify("LLM investigation (Claude)", labels, only, p_only, costs_only, f"sample of {len(chosen)}"),
        classify(
            "Hybrid ML + LLM + RL",
            labels,
            hybrid,
            [c["risk_score"] for c in chosen],
            costs_h,
            f"sample of {len(chosen)}; ROC-AUC is the ML score",
        ),
    ]
    faith = {
        "status": "ok", "citation_grounding": round(float(np.mean(grounded)), 4), "reports": len(grounded),
        "tokens": tokens, "note": "Share of cited passage ids that were really retrieved. It does not prove every claim is supported.",
    }  # fmt: skip
    return rows, faith


def run(df, llm_sample: int = 60, evidence_for=None) -> dict:
    test = df[df.split == "test"]
    cases = test.to_dict("records")
    labels = test.label.tolist()
    threshold = engine.load()["threshold"]
    ml = (test.risk_score >= threshold).astype(int).tolist()
    results = [
        classify("ML only", labels, ml, test.risk_score, ml, f"threshold {threshold:.0f} chosen on validation split"),
    ]
    acts = ppo_actions(cases)
    verdicts = []
    for c, a in zip(cases, acts, strict=True):
        floor, _ = governance.rule_floor(c["amount"], c["risk_score"], ACTIONS[a])
        verdicts.append(max(floor, ACTIONS[a], key=governance.ORDER.index))
    results.append(
        classify(
            "ML + RL + rules (no LLM)",
            labels,
            [v != "APPROVE_MONITOR" for v in verdicts],
            test.risk_score,
            [ANALYST_COST[v] for v in verdicts],
            "ROC-AUC is the ML score",
        )  # fmt: skip
    )
    faith = {"status": "not_run", "note": "Needs ANTHROPIC_API_KEY. Mock template output is not scored."}
    if get_settings().use_claude and evidence_for and llm_sample:
        rows, faith = llm_eval(cases, llm_sample, evidence_for)
        results += rows
    else:
        for name in ("LLM investigation (Claude)", "Hybrid ML + LLM + RL"):
            results.append({"name": name, "status": "not_run", "note": "Needs ANTHROPIC_API_KEY"})
    metrics_file = get_settings().models_dir / "rl" / "training_metrics.json"
    reward = json.loads(metrics_file.read_text())["trained"]["mean_reward"]
    out = {
        "test_rows": len(test), "test_fraud": int(sum(labels)), "approaches": results,
        "rl_mean_episode_reward": reward, "retrieval": retrieval_eval(), "faithfulness": faith,
    }  # fmt: skip
    (get_settings().data_dir / "evaluation" / "results.json").write_text(json.dumps(out, indent=2))
    return out
