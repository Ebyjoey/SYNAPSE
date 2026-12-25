import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Async, Badge, Card, Page, Pager, useFeedback } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { Txn, User } from "../types";

function Simulate({ close }: { close: () => void }) {
  const options = useApi("/transactions/options");
  const { run } = useFeedback();
  const [f, setF] = useState({
    customer_id: "C0000",
    amount: "5000",
    city: "Dubai",
    category: "crypto",
    new_device: true,
  });
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await run(() => api("/transactions/simulate", "POST", { ...f, amount: Number(f.amount) }), "Transaction scored")
    )
      close();
  }
  const select = (key: "city" | "category", values: string[]) => (
    <label className="text-sm capitalize">
      {key}
      <select className="input" value={f[key]} onChange={(e) => setF({ ...f, [key]: e.target.value })}>
        {values.map((v) => (
          <option key={v}>{v}</option>
        ))}
      </select>
    </label>
  );
  return (
    <Card title="Simulate a transaction (nothing real is executed)">
      <Async q={options}>
        {(o) => (
          <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <label className="text-sm">
              Customer
              <select
                className="input"
                value={f.customer_id}
                onChange={(e) => setF({ ...f, customer_id: e.target.value })}
              >
                {o.customers.map((c: any) => (
                  <option key={c.id} value={c.id}>
                    {c.id} · {c.name} ({c.home_city})
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm">
              Amount
              <input
                className="input"
                type="number"
                min="1"
                max="1000000"
                required
                value={f.amount}
                onChange={(e) => setF({ ...f, amount: e.target.value })}
              />
            </label>
            {select("city", o.cities)}
            {select("category", o.categories)}
            <label className="flex items-center gap-2 py-2 text-sm">
              <input
                type="checkbox"
                checked={f.new_device}
                onChange={(e) => setF({ ...f, new_device: e.target.checked })}
              />{" "}
              New device
            </label>
            <button className="btn">Score it</button>
          </form>
        )}
      </Async>
    </Card>
  );
}

export default function Transactions({ user }: { user: User }) {
  const [q, setQ] = useState("");
  const [level, setLevel] = useState("");
  const [page, setPage] = useState(1);
  const [sim, setSim] = useState(false);
  const list = useApi<Txn[]>(`/transactions?q=${encodeURIComponent(q)}&level=${level}&page=${page}&size=15`);
  const { run } = useFeedback();
  const nav = useNavigate();
  const canWrite = user.role !== "REVIEWER";

  async function open(t: Txn) {
    let id = 0;
    if (
      await run(
        async () => (id = (await api("/investigations", "POST", { transaction_id: t.id })).data.id),
        "Investigation opened",
      )
    )
      nav(`/cases/${id}`);
  }

  return (
    <Page
      title="Transaction Intelligence"
      help="Search every synthetic transaction with its anomaly score, risk band and case status."
      actions={
        canWrite && (
          <button className="btn" onClick={() => setSim(!sim)}>
            {sim ? "Close simulator" : "Simulate transaction"}
          </button>
        )
      }
    >
      {sim && <Simulate close={() => setSim(false)} />}
      <Card>
        <div className="mb-3 flex flex-wrap gap-3">
          <input
            aria-label="Search transactions"
            className="input max-w-xs"
            placeholder="Search ID, customer or city"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
          />
          <select
            aria-label="Risk level"
            className="input max-w-40"
            value={level}
            onChange={(e) => {
              setLevel(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All risk levels</option>
            <option>HIGH</option>
            <option>MEDIUM</option>
            <option>LOW</option>
          </select>
        </div>
        <Async q={list} empty="No transactions match your search.">
          {(rows: Txn[]) => (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th>Transaction</th>
                    <th>Customer</th>
                    <th>Amount</th>
                    <th>Location</th>
                    <th>Anomaly</th>
                    <th>Risk</th>
                    <th>Investigation</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((t) => (
                    <tr key={t.id}>
                      <td>
                        {t.id}
                        <div className="text-xs text-slate-500">{new Date(t.timestamp).toLocaleString()}</div>
                      </td>
                      <td>
                        {t.customer_name}
                        <div className="text-xs text-slate-500">{t.customer_id}</div>
                      </td>
                      <td>{t.amount.toLocaleString()}</td>
                      <td>
                        {t.city}
                        <div className="text-xs text-slate-500">{t.category}</div>
                      </td>
                      <td>{t.anomaly_score.toFixed(2)}</td>
                      <td>
                        {t.risk_score.toFixed(0)} <Badge v={t.risk_level} />
                      </td>
                      <td>
                        {t.investigation_status ? (
                          <button className="btn-ghost" onClick={() => nav(`/cases/${t.investigation_id}`)}>
                            {t.investigation_status.replaceAll("_", " ")}
                          </button>
                        ) : canWrite ? (
                          <button className="btn-ghost" onClick={() => open(t)}>
                            Open case
                          </button>
                        ) : (
                          "None"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Async>
        <Pager page={page} meta={list.meta} set={setPage} />
      </Card>
    </Page>
  );
}
