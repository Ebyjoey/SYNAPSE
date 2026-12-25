import { FormEvent, useState } from "react";
import { useParams } from "react-router-dom";
import { Async, Badge, Card, Page, Trace, useFeedback } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { CaseDetail as Detail, User } from "../types";

export default function CaseDetail({ user }: { user: User }) {
  const { id } = useParams();
  const q = useApi<Detail>(`/investigations/${id}`, 3000);
  const users = useApi<User[]>("/users");
  const { run, confirm } = useFeedback();
  const [comment, setComment] = useState("");
  const [kind, setKind] = useState("NOTE");
  const [review, setReview] = useState("");
  const base = `/investigations/${id}`;

  const status = async (next: string, label: string) => {
    if (await confirm(`${label}? This is recorded in the audit log.`))
      await run(() => api(`${base}/status`, "PATCH", { status: next }), "Status updated");
  };
  const decide = async (decision: string) => {
    if (await confirm(`Record ${decision.toLowerCase()} for this simulated recommendation?`))
      if (await run(() => api(`${base}/review`, "POST", { decision, comment: review }), "Review recorded"))
        setReview("");
  };
  const addComment = async (e: FormEvent) => {
    e.preventDefault();
    if (await run(() => api(`${base}/comments`, "POST", { body: comment, kind }), "Added")) setComment("");
  };

  return (
    <Async q={q}>
      {(c: Detail) => {
        const r = c.report;
        const works = user.role === "ADMIN" || user.role === "ANALYST";
        const canAI = works && ["ASSIGNED", "INVESTIGATING", "REJECTED"].includes(c.status);
        const reviewable = user.role !== "ANALYST" && ["PENDING_REVIEW", "ESCALATED"].includes(c.status);
        return (
          <Page
            title={`Case #${c.id}`}
            help={`${c.customer_name} · ${c.amount.toLocaleString()} in ${c.city} · ${c.transaction_id} · due ${new Date(c.due_at).toLocaleString()}`}
            actions={
              <div className="flex gap-2">
                <Badge v={c.priority} />
                <Badge v={c.status} />
              </div>
            }
          >
            <Card title="Actions">
              <div className="flex flex-wrap items-center gap-3">
                {user.role === "ADMIN" && ["NEW", "ASSIGNED", "INVESTIGATING", "REJECTED"].includes(c.status) && (
                  <select
                    aria-label="Assign to"
                    className="input max-w-52"
                    value={c.assignee_id ?? ""}
                    onChange={(e) =>
                      run(() => api(`${base}/assign`, "POST", { assignee_id: Number(e.target.value) }), "Assigned")
                    }
                  >
                    <option value="" disabled>
                      Assign to analyst…
                    </option>
                    {users.data
                      ?.filter((u) => u.role === "ANALYST" && u.is_active)
                      .map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.name}
                        </option>
                      ))}
                  </select>
                )}
                {user.role === "ADMIN" && (
                  <select
                    aria-label="Priority"
                    className="input max-w-40"
                    value={c.priority}
                    onChange={(e) =>
                      run(() => api(`${base}/priority`, "PATCH", { priority: e.target.value }), "Priority updated")
                    }
                  >
                    <option>HIGH</option>
                    <option>MEDIUM</option>
                    <option>LOW</option>
                  </select>
                )}
                {canAI && (
                  <button
                    className="btn"
                    disabled={c.ai_state === "RUNNING"}
                    onClick={() =>
                      run(() => api("/ai/investigate", "POST", { investigation_id: c.id }), "Investigation started")
                    }
                  >
                    {c.ai_state === "RUNNING" ? "Agents running…" : "Run AI investigation"}
                  </button>
                )}
                {works && c.status === "INVESTIGATING" && r && c.ai_state !== "RUNNING" && (
                  <>
                    <button className="btn-ghost" onClick={() => status("PENDING_REVIEW", "Submit for review")}>
                      Submit for review
                    </button>
                    <button className="btn-ghost" onClick={() => status("ESCALATED", "Escalate this case")}>
                      Escalate
                    </button>
                    {!c.requires_human && (
                      <button className="btn-ghost" onClick={() => status("CLOSED", "Close with no further action")}>
                        Close
                      </button>
                    )}
                  </>
                )}
                {works && ["APPROVED", "REJECTED"].includes(c.status) && (
                  <button className="btn-ghost" onClick={() => status("CLOSED", "Close this case")}>
                    Close
                  </button>
                )}
                <span className="text-sm text-slate-400">
                  Assignee: {c.assignee ?? "none"}
                  {c.requires_human && " · human approval required"}
                </span>
                {c.ai_state === "FAILED" && (
                  <span className="text-sm text-rose-300">The last AI run failed. You can retry.</span>
                )}
              </div>
              {reviewable && (
                <div className="mt-4 space-y-2">
                  <textarea
                    aria-label="Review comment"
                    className="input"
                    rows={2}
                    placeholder="Review comment (required)"
                    value={review}
                    onChange={(e) => setReview(e.target.value)}
                  />
                  <div className="flex gap-2">
                    <button className="btn" disabled={review.trim().length < 3} onClick={() => decide("APPROVED")}>
                      Approve
                    </button>
                    <button
                      className="btn-ghost"
                      disabled={review.trim().length < 3}
                      onClick={() => decide("REJECTED")}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              )}
            </Card>
            {r ? (
              <div className="grid gap-4 lg:grid-cols-2">
                <Card title={`Investigation report (${r.llm_mode})`}>
                  <p className="mb-3 text-sm">{r.report.summary}</p>
                  <h3 className="text-xs font-semibold text-blue-300 uppercase">Observed facts</h3>
                  <ul className="mb-3 list-disc pl-5 text-sm">
                    {r.report.facts.map((f) => (
                      <li key={f}>{f}</li>
                    ))}
                  </ul>
                  <h3 className="text-xs font-semibold text-amber-300 uppercase">Assumptions</h3>
                  <ul className="list-disc pl-5 text-sm">
                    {r.report.assumptions.map((f) => (
                      <li key={f}>{f}</li>
                    ))}
                  </ul>
                </Card>
                <Card title="Decision">
                  <p className="text-sm">
                    LLM suggests <Badge v={r.report.recommendation} /> · RL suggests <Badge v={r.rl.action} /> · Final{" "}
                    <Badge v={r.governance.final_action} />
                  </p>
                  <p className="mt-2 text-sm text-slate-400">
                    Safety rules: {r.governance.rule_reasons.join(", ") || "none triggered"}
                  </p>
                  {r.governance.insufficient_evidence && (
                    <p className="text-sm text-amber-300">Insufficient evidence flagged.</p>
                  )}
                  <h3 className="mt-3 text-xs font-semibold text-slate-400 uppercase">
                    Risk {r.risk.risk_score} · main factors
                  </h3>
                  {r.risk.top_factors.map((f) => (
                    <p key={f.feature} className="text-sm">
                      {f.feature} = {f.value}{" "}
                      <span className={f.impact > 0 ? "text-rose-300" : "text-emerald-300"}>
                        ({f.impact > 0 ? "+" : ""}
                        {f.impact})
                      </span>
                    </p>
                  ))}
                  <h3 className="mt-3 text-xs font-semibold text-slate-400 uppercase">Policy evidence</h3>
                  {r.policy.passages.map((p) => (
                    <details key={p.id} className="text-sm">
                      <summary className="cursor-pointer text-blue-300">
                        [{p.id}] {p.section}
                        {r.governance.valid_citations.includes(p.id) && " · cited"}
                      </summary>
                      <p>{p.text}</p>
                    </details>
                  ))}
                </Card>
                <Card title="Agent execution trace" className="lg:col-span-2">
                  <Trace steps={c.trace} />
                </Card>
              </div>
            ) : (
              <Card>
                <p className="text-sm text-slate-400">
                  No AI report yet.{" "}
                  {c.assignee
                    ? "Run the AI investigation to collect evidence."
                    : "An administrator needs to assign this case first."}
                </p>
              </Card>
            )}
            <div className="grid gap-4 lg:grid-cols-2">
              <Card title="Comments and evidence">
                {!c.comments.length && <p className="text-sm text-slate-500">No comments yet.</p>}
                {c.comments.map((m) => (
                  <div key={m.id} className="mb-2 text-sm">
                    <Badge v={m.kind} /> <b>{m.author}</b>: {m.body}
                  </div>
                ))}
                {c.status !== "CLOSED" && (
                  <form onSubmit={addComment} className="mt-3 flex gap-2">
                    <select
                      aria-label="Entry type"
                      className="input max-w-32"
                      value={kind}
                      onChange={(e) => setKind(e.target.value)}
                    >
                      <option value="NOTE">Note</option>
                      <option value="EVIDENCE">Evidence ref</option>
                    </select>
                    <input
                      aria-label="Comment"
                      className="input"
                      required
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder="Add a note or reference"
                    />
                    <button className="btn">Add</button>
                  </form>
                )}
              </Card>
              <Card title="Activity timeline">
                <ol className="space-y-2">
                  {c.timeline.map((t) => (
                    <li key={t.id} className="border-l-2 border-violet-500/50 pl-3 text-sm">
                      {t.action.replaceAll("_", " ")}
                      {t.detail.new ? ` → ${String(t.detail.new)}` : ""}
                      <div className="text-xs text-slate-500">
                        {t.actor} · {new Date(t.created_at).toLocaleString()}
                      </div>
                    </li>
                  ))}
                </ol>
              </Card>
            </div>
          </Page>
        );
      }}
    </Async>
  );
}
