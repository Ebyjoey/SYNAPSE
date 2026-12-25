import json
from types import SimpleNamespace as NS

from gymnasium.utils.env_checker import check_env

from app.agents import governance
from app.llm import client as llm
from app.ml import engine
from app.ml.features import add_features
from app.rag.store import chunk_documents, get_store
from app.rl import train as rl
from app.rl.env import BUDGET, EPISODE_LEN, InvestigationEnv
from app.services.seed import load_dataset
from app.simulation.generator import generate


def test_generator_is_reproducible_and_splits_by_time():
    a, b = generate(20, 200, 10, seed=1)[1], generate(20, 200, 10, seed=1)[1]
    assert a.equals(b)
    assert a[a.split == "train"].timestamp.max() <= a[a.split == "test"].timestamp.min()


def test_features_never_look_ahead():
    customers, df = generate(10, 150, 5, seed=2)
    full = add_features(customers, df)
    prefix = add_features(customers, df.iloc[:80])
    assert full.iloc[:80].reset_index(drop=True).equals(prefix.reset_index(drop=True))


def test_models_beat_chance_on_held_out_data():
    from sklearn.metrics import roc_auc_score

    df = load_dataset()
    test = df[df.split == "test"]
    assert roc_auc_score(test.label, test.risk_score) > 0.8
    assert test.risk_score.between(0, 100).all()
    assert engine.explain(test.iloc[0].to_dict())


def cases():
    df = load_dataset()
    return df[df.split == "val"].to_dict("records")


def test_env_contract_and_budget():
    env = InvestigationEnv(cases())
    check_env(env, skip_render_check=True)
    env.reset(seed=0)
    spent = sum(env.step(2)[4]["cost"] for _ in range(EPISODE_LEN))
    assert spent <= BUDGET


def test_saved_policy_beats_approving_everything():
    test = cases()
    model = rl.load_policy()
    assert rl.evaluate(rl.predictor(model), test, 30)["mean_reward"] > rl.evaluate(lambda o: 0, test, 30)["mean_reward"]


def test_retrieval_returns_citable_chunks():
    assert len({c["id"] for c in chunk_documents()}) == len(chunk_documents())
    hits = get_store().search("impossible travel between cities")
    assert hits[0]["source"] == "unusual_patterns"
    assert get_store().search("zzqx plmk vbnt") == []


def report(**kw):
    return {"recommendation": "APPROVE_MONITOR", "policy_citations": ["a#1", "made#up"], "insufficient_evidence": False, **kw}


def test_llm_cannot_lower_the_safety_floor():
    v = governance.review(50_000, 10, "APPROVE_MONITOR", report(), {"a#1"})
    assert v["final_action"] == "ESCALATE" and v["llm_overridden"] and v["requires_human_approval"]
    assert v["rejected_citations"] == ["made#up"]


def test_claude_requests_with_stubbed_sdk(monkeypatch):
    """Checks request shape and the tool loop without calling the real API."""
    seen = []
    answer = {"summary": "s", "facts": [], "assumptions": [], "policy_citations": [], "suspicion_probability": 0.2,
              "recommendation": "FLAG", "insufficient_evidence": True}  # fmt: skip
    usage = NS(input_tokens=1, output_tokens=1)
    replies = [
        NS(stop_reason="end_turn", usage=usage, content=[NS(type="text", text=json.dumps(answer))]),
        NS(
            stop_reason="tool_use",
            content=[NS(type="tool_use", id="t1", name="retrieve_financial_policy", input={"query": "escalation"})],
        ),
        NS(stop_reason="end_turn", content=[NS(type="text", text="done")]),
    ]

    def create(**kw):
        seen.append(kw)
        return replies.pop(0)

    monkeypatch.setattr(llm, "_client", lambda: NS(messages=NS(create=create)))
    result, _ = llm.claude_report({"x": 1})
    assert result.recommendation == "FLAG"
    assert seen[0]["output_config"]["format"]["type"] == "json_schema" and "tool_choice" not in seen[0]
    calls = []
    box = NS(call=lambda agent, name, args: calls.append(name) or {"ok": True})
    assert llm.claude_chat(box, "q?", None, []) == "done"
    assert calls == ["retrieve_financial_policy"]
    assert seen[-1]["messages"][-1]["content"][0]["tool_use_id"] == "t1"
