import json
from functools import lru_cache

import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.monitor import Monitor

from app.config import get_settings
from app.rl.env import ACTIONS, InvestigationEnv, observation


def model_path():
    return get_settings().models_dir / "rl" / "ppo_investigator.zip"


class History(BaseCallback):
    def __init__(self):
        super().__init__()
        self.episodes: list[dict] = []

    def _on_step(self) -> bool:
        for info in self.locals["infos"]:
            if "episode" in info:
                self.episodes.append({"timestep": self.num_timesteps, "reward": round(info["episode"]["r"] * 10, 2)})
        return True


def evaluate(policy, cases: list[dict], episodes: int = 200, seed: int = 1000) -> dict:
    """Play fixed-seed episodes; `policy(obs) -> action`. Rewards are in unscaled units."""
    env = InvestigationEnv(cases)
    rewards, actions = [], [0, 0, 0]
    tp = fp = fn = cost = 0
    for ep in range(episodes):
        obs, _ = env.reset(seed=seed + ep)
        total, done = 0.0, False
        while not done:
            obs, r, done, _, info = env.step(policy(obs))
            total += r * 10
            actions[info["action"]] += 1
            flagged = info["action"] != 0
            tp += flagged and info["label"] == 1
            fp += flagged and info["label"] == 0
            fn += (not flagged) and info["label"] == 1
            cost += info["cost"]
        rewards.append(total)
    return {
        "mean_reward": round(float(np.mean(rewards)), 2),
        "std_reward": round(float(np.std(rewards)), 2),
        "precision": round(tp / max(tp + fp, 1), 4),
        "recall": round(tp / max(tp + fn, 1), 4),
        "avg_cost": round(cost / episodes, 2),
        "actions": dict(zip(ACTIONS, actions, strict=True)),
    }


def predictor(model):
    return lambda obs: int(model.predict(obs, deterministic=True)[0])


def train(train_cases: list[dict], test_cases: list[dict], timesteps: int = 150_000, seed: int = 7, save: bool = True) -> dict:
    env = Monitor(InvestigationEnv(train_cases, fraud_rate=0.12))
    model = PPO("MlpPolicy", env, seed=seed, n_steps=2048, batch_size=256, gamma=0.95, ent_coef=0.01, device="cpu")
    untrained = evaluate(predictor(model), test_cases)
    history = History()
    model.learn(total_timesteps=timesteps, callback=history)
    metrics = {
        "timesteps": timesteps,
        "seed": seed,
        "episodes": history.episodes,
        "untrained": untrained,
        "trained": evaluate(predictor(model), test_cases),
        # Reference baselines so PPO is not only compared with a random network.
        "threshold_rule": evaluate(lambda o: 2 if o[0] >= 0.7 else 1 if o[0] >= 0.35 else 0, test_cases),
        "approve_all": evaluate(lambda o: 0, test_cases),
    }
    if save:
        model_path().parent.mkdir(parents=True, exist_ok=True)
        model.save(model_path())
        (model_path().parent / "training_metrics.json").write_text(json.dumps(metrics))
        load_policy.cache_clear()
    return metrics


@lru_cache(maxsize=1)
def load_policy():
    return PPO.load(model_path(), device="cpu")


def recommend(case: dict) -> dict:
    """Recommendation for a single case, assuming a fresh desk budget."""
    import torch

    model = load_policy()
    obs = observation(case)
    with torch.no_grad():
        tensor, _ = model.policy.obs_to_tensor(obs)
        probs = model.policy.get_distribution(tensor).distribution.probs[0].tolist()
    action = int(np.argmax(probs))
    return {"action": ACTIONS[action], "probabilities": {a: round(p, 3) for a, p in zip(ACTIONS, probs, strict=True)}}
