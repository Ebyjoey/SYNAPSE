import { Async, Badge, Card, Page, Stat } from "../components/ui";
import { useApi } from "../hooks/useApi";

export default function CommandCenter() {
  const overview = useApi("/analytics/overview", 10000);
  const perf = useApi("/analytics/performance");
  const ml = perf.data?.evaluation?.approaches?.[0];
  return (
    <Page
      title="Command Center"
      help="A live view of the simulated bank: what was flagged and what still needs attention."
    >
      <Async q={overview}>
        {(d) => (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Stat label="Transactions processed" value={d.total_transactions.toLocaleString()} />
              <Stat label="Suspicious identified" value={d.suspicious.toLocaleString()} hint="Medium or high risk" />
              <Stat
                label="System risk level"
                value={d.system_risk}
                hint={`${Math.round(d.recent_high_share * 100)}% of the latest 40 are high risk`}
              />
              <Stat
                label="Active investigations"
                value={d.active_investigations}
                hint={`${d.my_pending} waiting on you`}
              />
              <Stat
                label="ML F1 (held-out)"
                value={ml?.f1 ?? "—"}
                hint={ml ? `precision ${ml.precision} · recall ${ml.recall}` : "Run scripts/evaluate.py"}
              />
              <Stat label="ML ROC-AUC" value={ml?.roc_auc ?? "—"} />
              <Stat label="RL training status" value={d.rl_status} />
              <Stat
                label="LLM mode"
                value={<Badge v={d.llm_mode} />}
                hint={d.llm_mode === "mock" ? "No API key: responses are templates" : "Live Claude API"}
              />
            </div>
            <Card title="Latest simulated transactions">
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Customer</th>
                      <th>Amount</th>
                      <th>City</th>
                      <th>Risk</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.activity.map((t: any) => (
                      <tr key={t.id}>
                        <td>{t.id}</td>
                        <td>{t.customer}</td>
                        <td>{t.amount.toLocaleString()}</td>
                        <td>{t.city}</td>
                        <td>
                          {t.risk_score.toFixed(0)} <Badge v={t.risk_level} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </>
        )}
      </Async>
    </Page>
  );
}
