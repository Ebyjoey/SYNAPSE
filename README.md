# SYNAPSE — Self-Learning Financial Intelligence Network

A simulated banking risk-investigation platform that combines ML risk scoring, retrieval-augmented policy lookup, LangGraph agents, Claude, and a PPO reinforcement-learning agent with a role-based case workflow.

> Synthetic data only. No real accounts, no real transactions. Without `ANTHROPIC_API_KEY` the LLM steps run in a **labelled mock mode**.

![Case detail](docs/screenshots/case-detail.png)

## What it does
- Scores transactions with Isolation Forest, XGBoost and Random Forest, with per-feature explanations.
- Runs a LangGraph pipeline: evidence → risk → RL → policy retrieval → report → deterministic governance.
- Lets Claude call tools in a chat loop and return schema-validated reports with policy citations.
- Trains a PPO policy that allocates a limited investigation budget.
- Manages cases: assignment, AI investigation, analyst decision, reviewer approval, closure, audit trail, notifications, live updates.
- JWT auth with ADMIN, ANALYST and REVIEWER roles enforced on the server.

**Stack:** React, TypeScript, Vite, Tailwind, Framer Motion, Recharts · FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL · LangGraph, ChromaDB, Anthropic SDK · scikit-learn, XGBoost, Gymnasium, Stable-Baselines3 · Docker, GitHub Actions, pytest, Vitest, Playwright.

## Quick start
    cp .env.example .env            # optionally add ANTHROPIC_API_KEY
    docker compose up --build       # open http://localhost:8080

Without Docker (Python 3.13, Node 22; uses SQLite):

    python -m venv .venv && source .venv/bin/activate
    pip install -r backend/requirements-dev.txt
    cd backend && uvicorn app.main:app --reload
    # second terminal
    cd frontend && npm ci && npm run dev      # http://localhost:5173

Demo accounts (password `Synapse-demo-1`): `admin@`, `analyst@`, `analyst2@`, `reviewer@synapse.dev`. API docs: http://localhost:8000/docs

**Five-minute tour:** sign in as analyst → My Workspace → open an assigned case → Run AI investigation → Escalate → sign in as reviewer → approve → check Governance.

## Measured results
Held-out latest 20% of the synthetic data (2,509 transactions, 113 labelled suspicious):

| Approach | Precision | Recall | F1 | ROC-AUC | FPR |
|---|---|---|---|---|---|
| ML only | 0.804 | 0.726 | **0.763** | 0.913 | 0.008 |
| ML + RL + rules | 0.492 | **0.805** | 0.611 | 0.913 | 0.039 |
| LLM only / full hybrid | not run (needs an API key) | | | | |

| Policy (200 fixed-seed episodes) | Mean reward | Precision | Recall |
|---|---|---|---|
| Untrained PPO | -34.4 | 0.050 | 0.109 |
| **Trained PPO** | **66.0** | 0.523 | 0.809 |
| Threshold rule | 59.7 | 0.870 | 0.686 |
| Approve all | -8.0 | 0.000 | 0.000 |

**Reading this honestly:** PPO learned a real policy and earns the most reward, but it does so by trading precision for recall, because the reward penalises a miss far more than a false alarm. The ML-only baseline has the better F1. Which is preferable depends on the cost of a missed case. See [docs/evaluation.md](docs/evaluation.md).

Retrieval over 15 labelled queries (TF-IDF fallback backend): hit@1 0.80, hit@3 1.00, MRR 0.89.

## Reproduce
    cd backend
    python scripts/train.py       # data, ML models, PPO
    python scripts/evaluate.py    # writes data/evaluation/results.json
    pytest                        # backend tests
    cd ../frontend && npm test && npm run e2e   # e2e needs both servers running

## Screens
| | |
|---|---|
| ![Command center](docs/screenshots/command-center.png) | ![RL lab](docs/screenshots/rl-lab.png) |
| ![Evaluation](docs/screenshots/evaluation.png) | ![Cases](docs/screenshots/cases.png) |

## Documentation
[Architecture](docs/architecture.md) · [System](docs/system_architecture.md) · [Methodology](docs/methodology.md) · [Evaluation](docs/evaluation.md) · [API](docs/api_documentation.md) · [Database](docs/database_schema.md) · [Auth](docs/authentication_and_authorization.md) · [Workflow](docs/investigation_workflow.md) · [Testing](docs/testing_strategy.md) · [Deployment](docs/deployment_guide.md) · [Decisions](docs/engineering_decisions.md) · [Limitations](docs/known_limitations.md)
