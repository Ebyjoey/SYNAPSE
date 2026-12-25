import { useState } from "react";
import { Bars, Trend } from "../charts/charts";
import { Async, Badge, Card, Page, Stat, useFeedback } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { User } from "../types";

const POLICIES = [
  ["untrained", "Untrained PPO"],
  ["trained", "Trained PPO"],
  ["threshold_rule", "Threshold rule"],
  ["approve_all", "Approve all"],
];

export default function RLLab({ user }: { user: User }) {
  const q = useApi("/rl/metrics", 5000);
  const { run, confirm } = useFeedback();
  const [steps, setSteps] = useState(50000);
  const running = q.data?.runs?.[0]?.status === "RUNNING";
  const train = async () => {
    if (await confirm(`Retrain for ${steps} timesteps? This replaces the saved policy.`))
      await run(() => api("/rl/train", "POST", { timesteps: steps }), "Training started");
  };
  return (
    <Page
      title="RL Training Lab"
      help="A PPO agent learns to spend a limited investigation budget. Rewards come from the simulator."
      actions={
        user.role === "ADMIN" && (
          <div className="flex items-center gap-2">
            <select
              aria-label="Timesteps"
              className="input"
              value={steps}
              onChange={(e) => setSteps(Number(e.target.value))}
            >
              {[20000, 50000, 150000].map((n) => (
                <option key={n} value={n}>
                  {n.toLocaleString()} steps
                </option>
              ))}
            </select>
            <button className="btn whitespace-nowrap" disabled={running} onClick={train}>
              {running ? "Training…" : "Train policy"}
            </button>
          </div>
        )
      }
    >
      <Async q={q}>
        {(d) => {
          const t = d.training;
          if (!t)
            return (
              <Card>
                <p>No trained model yet. Run scripts/train.py.</p>
              </Card>
            );
          const smooth = t.episodes.map((e: any, i: number) => {
            const w = t.episodes.slice(Math.max(0, i - 49), i + 1);
            return {
              timestep: e.timestep,
              reward: Math.round(w.reduce((s: number, x: any) => s + x.reward, 0) / w.length),
            };
          });
          return (
            <>
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <Stat
                  label="Timesteps"
                  value={t.timesteps.toLocaleString()}
                  hint={`${t.episodes.length} episodes, seed ${t.seed}`}
                />
                <Stat label="Untrained reward" value={t.untrained.mean_reward} />
                <Stat label="Trained reward" value={t.trained.mean_reward} hint={`± ${t.trained.std_reward}`} />
                <Stat label="Latest UI run" value={d.runs[0] ? <Badge v={d.runs[0].status} /> : "None"} />
              </div>
              <Card title="Episode reward (50-episode moving average)">
                <Trend data={smooth} x="timestep" y="reward" />
              </Card>
              <div className="grid gap-4 lg:grid-cols-2">
                <Card title="Mean reward by policy (same test episodes)">
                  <Bars
                    data={POLICIES.map(([k, name]) => ({ name, reward: t[k].mean_reward }))}
                    x="name"
                    keys={["reward"]}
                  />
                </Card>
                <Card title="Action distribution">
                  <Bars
                    data={Object.keys(t.trained.actions).map((a) => ({
                      action: a.replace("_MONITOR", ""),
                      untrained: t.untrained.actions[a],
                      trained: t.trained.actions[a],
                    }))}
                    x="action"
                    keys={["untrained", "trained"]}
                  />
                </Card>
              </div>
              <Card title="Policy performance">
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr>
                        <th>Policy</th>
                        <th>Reward</th>
                        <th>Precision</th>
                        <th>Recall</th>
                        <th>Cost / episode</th>
                      </tr>
                    </thead>
                    <tbody>
                      {POLICIES.map(([k, name]) => (
                        <tr key={k}>
                          <td>{name}</td>
                          <td>{t[k].mean_reward}</td>
                          <td>{t[k].precision}</td>
                          <td>{t[k].recall}</td>
                          <td>{t[k].avg_cost}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </>
          );
        }}
      </Async>
    </Page>
  );
}
