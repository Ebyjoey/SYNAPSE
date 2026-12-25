import { useState } from "react";
import { Link } from "react-router-dom";
import { Async, Badge, Card, Page, Pager, useFeedback } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { Case, User } from "../types";

function Admin({ me }: { me: User }) {
  const users = useApi<User[]>("/users");
  const policies = useApi("/policies");
  const { run, confirm } = useFeedback();
  const [edit, setEdit] = useState<{ name: string; content: string }>();
  const patch = async (u: User, body: object) => {
    if (await confirm(`Change access for ${u.name}?`))
      await run(() => api(`/users/${u.id}`, "PATCH", body), "User updated");
  };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="User management">
        <Async q={users}>
          {(rows: User[]) => (
            <table className="w-full">
              <tbody>
                {rows.map((u) => (
                  <tr key={u.id}>
                    <td>
                      {u.name}
                      <div className="text-xs text-slate-500">{u.email}</div>
                    </td>
                    <td>
                      <select
                        aria-label={`Role for ${u.name}`}
                        className="input"
                        disabled={u.id === me.id}
                        value={u.role}
                        onChange={(e) => patch(u, { role: e.target.value })}
                      >
                        <option>ADMIN</option>
                        <option>ANALYST</option>
                        <option>REVIEWER</option>
                      </select>
                    </td>
                    <td>
                      <button
                        className="btn-ghost"
                        disabled={u.id === me.id}
                        onClick={() => patch(u, { is_active: !u.is_active })}
                      >
                        {u.is_active ? "Disable" : "Enable"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Async>
      </Card>
      <Card title="Policy documents">
        <Async q={policies}>
          {(docs: { name: string; content: string }[]) => (
            <div className="flex flex-wrap gap-2">
              {docs.map((d) => (
                <button key={d.name} className="btn-ghost" onClick={() => setEdit(d)}>
                  {d.name}
                </button>
              ))}
            </div>
          )}
        </Async>
        {edit && (
          <div className="mt-3 space-y-2">
            <textarea
              aria-label="Policy text"
              className="input font-mono"
              rows={12}
              value={edit.content}
              onChange={(e) => setEdit({ ...edit, content: e.target.value })}
            />
            <button
              className="btn"
              onClick={() =>
                run(() => api(`/policies/${edit.name}`, "PUT", { content: edit.content }), "Saved and re-indexed")
              }
            >
              Save and re-index
            </button>
            <button className="btn-ghost ml-2" onClick={() => setEdit(undefined)}>
              Close
            </button>
          </div>
        )}
      </Card>
    </div>
  );
}

export default function Governance({ user }: { user: User }) {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const audit = useApi(`/audit?page=${page}&q=${encodeURIComponent(q)}`);
  const cases = useApi<Case[]>("/investigations?size=100");
  const human = cases.data?.filter((c) => c.requires_human) ?? [];
  return (
    <Page title="Audit and Governance" help="Who did what, when, and which cases need or received human approval.">
      <Card title="Human approval status">
        {!human.length && <p className="text-sm text-slate-500">No case has required human approval yet.</p>}
        <div className="flex flex-wrap gap-3">
          {human.map((c) => (
            <Link key={c.id} to={`/cases/${c.id}`} className="text-sm">
              #{c.id} {c.customer_name} <Badge v={c.status} />
            </Link>
          ))}
        </div>
      </Card>
      <Card title="Timestamped action history">
        <input
          aria-label="Search audit log"
          className="input mb-3 max-w-xs"
          placeholder="Filter by actor or action"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
        />
        <Async q={audit} empty="No audit entries match.">
          {(rows) => (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Actor</th>
                    <th>Action</th>
                    <th>Case</th>
                    <th>Decision and evidence</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r: any) => (
                    <tr key={r.id}>
                      <td className="whitespace-nowrap">{new Date(r.created_at).toLocaleString()}</td>
                      <td>{r.actor}</td>
                      <td>{r.action}</td>
                      <td>
                        {r.investigation_id ? (
                          <Link className="text-blue-300 underline" to={`/cases/${r.investigation_id}`}>
                            #{r.investigation_id}
                          </Link>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="max-w-md text-xs break-words text-slate-400">
                        {Object.entries(r.detail)
                          .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`)
                          .join(" · ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Async>
        <Pager page={page} meta={audit.meta} set={setPage} />
      </Card>
      {user.role === "ADMIN" && <Admin me={user} />}
    </Page>
  );
}
