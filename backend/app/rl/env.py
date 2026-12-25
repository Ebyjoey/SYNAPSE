"""Gymnasium simulation of an investigation desk with a limited daily analyst budget."""

import gymnasium as gym
import numpy as np
from gymnasium import spaces

APPROVE, FLAG, ESCALATE = 0, 1, 2
ACTIONS = ["APPROVE_MONITOR", "FLAG", "ESCALATE"]
COST = {APPROVE: 0, FLAG: 1, ESCALATE: 3}
# REWARD[label][action]; investigation cost is subtracted separately.
REWARD = {1: {APPROVE: -12.0, FLAG: 8.0, ESCALATE: 11.0}, 0: {APPROVE: 0.5, FLAG: -1.0, ESCALATE: -2.5}}
EPISODE_LEN = 100
BUDGET = 30


def observation(case: dict, budget_left: float = 1.0, time_left: float = 1.0) -> np.ndarray:
    return np.array(
        [
            case["risk_score"] / 100,
            case["xgb_prob"],
            case["anomaly_score"],
            np.clip(case["amount_z"] / 10, -1, 1),
            np.clip(case["amount_log"] / 10, 0, 1),
            np.clip(case["count_1h"] / 5, 0, 1),
            np.clip(case["speed_kmh"] / 2000, 0, 1),
            case["new_device"],
            budget_left,
            time_left,
        ],
        dtype=np.float32,
    )


class InvestigationEnv(gym.Env):
    def __init__(self, cases: list[dict], fraud_rate: float | None = None):
        super().__init__()
        self.cases = cases
        self.fraud = [i for i, c in enumerate(cases) if c["label"] == 1]
        self.legit = [i for i, c in enumerate(cases) if c["label"] == 0]
        self.fraud_rate = fraud_rate  # oversample fraud during training only
        self.observation_space = spaces.Box(-1.0, 1.0, (10,), np.float32)
        self.action_space = spaces.Discrete(3)

    def _draw(self) -> dict:
        if self.fraud_rate is None:
            return self.cases[self.np_random.integers(len(self.cases))]
        pool = self.fraud if self.np_random.random() < self.fraud_rate else self.legit
        return self.cases[pool[self.np_random.integers(len(pool))]]

    def _obs(self):
        return observation(self.case, self.budget / BUDGET, 1 - self.t / EPISODE_LEN)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.t, self.budget = 0, BUDGET
        self.case = self._draw()
        return self._obs(), {}

    def step(self, action):
        action = int(action)
        # Without budget the desk cannot investigate: the action degrades to approve.
        effective = action if COST[action] <= self.budget else APPROVE
        self.budget -= COST[effective]
        label = self.case["label"]
        reward = REWARD[label][effective] - 0.3 * COST[effective]
        info = {"label": label, "action": effective, "cost": COST[effective]}
        self.t += 1
        done = self.t >= EPISODE_LEN
        self.case = self._draw()
        return self._obs(), reward / 10, done, False, info
