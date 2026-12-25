# Methodology

## Data
`simulation/generator.py` (seed 42): 200 customers, about 12.5k transactions over 90 days. Four injected patterns: velocity burst, account takeover, geographic jump, and subtle fraud. Legitimate travel, large purchases, new devices and 0.4% label noise prevent trivial separation. **Labels describe the simulator, not real fraud.**

## Splits
By time: 60% trains the ML models, the next 20% selects the threshold and trains PPO (so PPO sees out-of-sample ML scores), the last 20% is reported.

## Features
Causal only: amount, z-score and ratio against history, 1h/24h velocity, distance and implied speed, distance from home, night, new device, new category.

## Risk score
`100 × (0.45·XGBoost + 0.35·RandomForest + 0.20·IsolationForest)`. The weights are a design choice and were not tuned. LOW < 35 ≤ MEDIUM < 70 ≤ HIGH.

## Reinforcement learning
Episode: 100 cases, 30 budget units. Actions: approve (cost 0), flag (1), escalate (3). Unaffordable actions become approve.

| Label | Approve | Flag | Escalate |
|---|---|---|---|
| suspicious | -12 | +8 | +11 |
| legitimate | +0.5 | -1 | -2.5 |

Minus 0.3 × cost. PPO: 150k steps, seed 7, fraud oversampled to 12% in training only. Cases are independent, so this is close to a budgeted contextual bandit: the sequential element is only the budget.

## RAG
Markdown policies are chunked by section, embedded with all-MiniLM-L6-v2 (TF-IDF + SVD if the model cannot be loaded), and stored in ChromaDB. Hits under a similarity floor are dropped, which yields "insufficient evidence".
