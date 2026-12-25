import { useState } from "react";
import { Link } from "react-router-dom";
import { Async, Badge, Card, Page, Pager } from "../components/ui";
import { useApi } from "../hooks/useApi";
import type { Case, User } from "../types";

const STATUSES = ["NEW", "ASSIGNED", "INVESTIGATING", "PENDING_REVIEW", "ESCALATED", "APPROVED", "REJECTED", "CLOSED"];

export default function Cases({ user }: { user: User }) {
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const list = useApi<Case[]>(
    `/investigations?status=${status}&priority=${priority}&q=${encodeURIComponent(q)}&page=${page}&size=15`,
  );
  const overview = useApi("/analytics/overview");
  const filter = (label: string, value: string, set: (v: string) => void, options: string[]) => (
    <select
      aria-label={label}
      className="input max-w-44"
      value={value}
      onChange={(e) => {
        set(e.target.value);
        setPage(1);
      }}
    >
      <option value="">All {label.toLowerCase()}</option>
      {options.map((o) => (
        <option key={o} value={o}>
          {o.replaceAll("_", " ")}
        </option>
      ))}
    </select>
  );
  return (
    <Page
      title={user.role === "ANALYST" ? "My Workspace" : "Case Queue"}
      help={
        user.role === "ANALYST"
          ? `Cases assigned to you. ${overview.data?.my_pending ?? 0} still need action.`
          : "Every investigation. Filter by 'Escalated' or 'Pending review' to find decisions waiting."
      }
    >
      <Card>
        <div className="mb-3 flex flex-wrap gap-3">
          <input
            aria-label="Search cases"
            className="input max-w-xs"
            placeholder="Search customer or transaction"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(1);
            }}
          />
          {filter("Statuses", status, setStatus, STATUSES)}
          {filter("Priorities", priority, setPriority, ["HIGH", "MEDIUM", "LOW"])}
        </div>
        <Async q={list} empty="No cases here. Open one from Transaction Intelligence.">
          {(rows: Case[]) => (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th>Case</th>
                    <th>Customer</th>
                    <th>Amount</th>
                    <th>Priority</th>
                    <th>Status</th>
                    <th>Assignee</th>
                    <th>Due</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <tr key={c.id}>
                      <td>
                        <Link className="text-blue-300 underline" to={`/cases/${c.id}`}>
                          #{c.id}
                        </Link>
                      </td>
                      <td>{c.customer_name}</td>
                      <td>{c.amount.toLocaleString()}</td>
                      <td>
                        <Badge v={c.priority} />
                      </td>
                      <td>
                        <Badge v={c.status} />
                      </td>
                      <td>{c.assignee ?? "Unassigned"}</td>
                      <td>{new Date(c.due_at).toLocaleDateString()}</td>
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
