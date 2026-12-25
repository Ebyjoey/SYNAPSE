import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.tools import ToolBox  # noqa: E402
from app.database.db import SessionLocal  # noqa: E402
from app.evaluation.run import run  # noqa: E402
from app.services.seed import load_dataset, seed  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--llm-sample", type=int, default=60, help="cases sent to Claude if a key is set")
args = p.parse_args()

seed()
with SessionLocal() as db:

    def evidence_for(case):
        box, tid = ToolBox(db), {"transaction_id": case["id"]}
        ev = {
            "transaction": box.get_transaction_details(**tid),
            "history": box.get_customer_history(**tid),
            "risk": box.calculate_risk_score(**tid),
            "anomaly": box.run_anomaly_detection(**tid),
            "rl": box.get_rl_recommendation(**tid),
            "policy": box.retrieve_financial_policy("risk investigation escalation unusual amount velocity travel device"),
        }
        return ev, set(box.retrieved)

    print(json.dumps(run(load_dataset(), args.llm_sample, evidence_for), indent=2))
