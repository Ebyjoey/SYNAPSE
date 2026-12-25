import { Bars } from "../charts/charts";
import { Async, Card, Page, Stat } from "../components/ui";
import { useApi } from "../hooks/useApi";

export default function Evaluation() {
  const q = useApi("/analytics/performance");
  return (
    <Page
      title="Model Evaluation"
      help="Computed by scripts/evaluate.py on the latest 20% of synthetic data. These say nothing about real-world fraud."
    >
      <Async q={q}>
        {({ evaluation: e }) => {
          if (!e)
            return (
              <Card>
                <p>No results yet. Run scripts/evaluate.py.</p>
              </Card>
            );
          const ran = e.approaches.filter((a: any) => a.status === "ok");
          const skipped = e.approaches.filter((a: any) => a.status !== "ok");
          return (
            <>
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <Stat label="Test transactions" value={e.test_rows} hint={`${e.test_fraud} labelled suspicious`} />
                <Stat label="RL mean episode reward" value={e.rl_mean_episode_reward} />
                <Stat
                  label={`Retrieval hit@${e.retrieval.k}`}
                  value={e.retrieval.hit_at_k}
                  hint={`MRR ${e.retrieval.mrr} · ${e.retrieval.backend}`}
                />
                <Stat
                  label="LLM faithfulness"
                  value={e.faithfulness.citation_grounding ?? "Not run"}
                  hint={e.faithfulness.note}
                />
              </div>
              {skipped.length > 0 && (
                <Card>
                  <p className="text-sm text-amber-300">
                    Not run: {skipped.map((s: any) => s.name).join(", ")}. {skipped[0].note}.
                  </p>
                </Card>
              )}
              <div className="grid gap-4 lg:grid-cols-2">
                <Card title="Precision, recall, F1">
                  <Bars data={ran} x="name" keys={["precision", "recall", "f1"]} />
                </Card>
                <Card title="Error rates">
                  <Bars data={ran} x="name" keys={["false_positive_rate", "false_negative_rate"]} />
                </Card>
                <Card title="Average investigation cost per transaction">
                  <Bars data={ran} x="name" keys={["avg_investigation_cost"]} />
                </Card>
                <Card title="Confusion matrices">
                  {ran.map((a: any) => (
                    <div key={a.name} className="mb-4">
                      <h3 className="text-sm font-medium">
                        {a.name}{" "}
                        <span className="text-slate-500">
                          · ROC-AUC {a.roc_auc} · {a.note}
                        </span>
                      </h3>
                      <table className="mt-1 w-full">
                        <thead>
                          <tr>
                            <th></th>
                            <th>Predicted normal</th>
                            <th>Predicted suspicious</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr>
                            <td>Actually normal</td>
                            <td>{a.confusion.tn}</td>
                            <td className="text-amber-300">{a.confusion.fp} false positives</td>
                          </tr>
                          <tr>
                            <td>Actually suspicious</td>
                            <td className="text-rose-300">{a.confusion.fn} missed</td>
                            <td>{a.confusion.tp}</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  ))}
                </Card>
              </div>
            </>
          );
        }}
      </Async>
    </Page>
  );
}
