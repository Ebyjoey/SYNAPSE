import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Card, Page, Trace } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";
import type { Passage, Step, Txn } from "../types";

interface Msg {
  role: "user" | "assistant";
  content: string;
}
const EXAMPLES = [
  "Why is this transaction suspicious?",
  "What does policy say about escalation?",
  "Does this customer need verification?",
];

export default function Lab() {
  const risky = useApi<Txn[]>("/transactions?level=HIGH&size=50");
  const [tid, setTid] = useState("");
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Msg[]>([]);
  const [last, setLast] = useState<{ trace: Step[]; documents: Passage[]; llm_mode: string }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const selected = risky.data?.find((t) => t.id === tid);

  async function ask(text: string) {
    setBusy(true);
    setError("");
    try {
      const { data } = await api("/ai/chat", "POST", {
        question: text,
        transaction_id: tid || null,
        history: messages.slice(-6).map((m) => ({ ...m, content: m.content.slice(0, 4000) })),
      });
      setMessages((m) => [...m, { role: "user", content: text }, { role: "assistant", content: data.answer }]);
      setLast(data);
      setQuestion("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const submit = (e: FormEvent) => {
    e.preventDefault();
    ask(question);
  };

  return (
    <Page
      title="AI Investigation Lab"
      help="Ask about a transaction. See which tools ran and which policies were retrieved."
      actions={last && <Badge v={last.llm_mode} />}
    >
      <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
        <Card title="Conversation">
          <select aria-label="Transaction" className="input mb-3" value={tid} onChange={(e) => setTid(e.target.value)}>
            <option value="">No transaction selected (policy questions)</option>
            {risky.data?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.id} · {t.customer_name} · {t.amount} {t.city} · risk {t.risk_score.toFixed(0)}
              </option>
            ))}
          </select>
          {selected && (
            <p className="mb-3 text-sm text-slate-400">
              To run the full multi-agent investigation,{" "}
              <Link
                className="text-blue-300 underline"
                to={selected.investigation_id ? `/cases/${selected.investigation_id}` : "/transactions"}
              >
                {selected.investigation_id ? `open case #${selected.investigation_id}` : "open a case first"}
              </Link>
              .
            </p>
          )}
          <div className="max-h-[28rem] space-y-2 overflow-y-auto">
            {!messages.length && <p className="text-sm text-slate-500">Try one of the example questions below.</p>}
            {messages.map((m, i) => (
              <div
                key={i}
                className={`rounded-xl px-3 py-2 text-sm whitespace-pre-wrap ${m.role === "user" ? "ml-10 bg-blue-600/30" : "mr-10 bg-white/5"}`}
              >
                {m.content}
              </div>
            ))}
            {busy && (
              <p role="status" className="animate-pulse text-sm text-slate-400">
                Agents are working…
              </p>
            )}
          </div>
          {error && (
            <p role="alert" className="mt-2 text-sm text-rose-300">
              {error}
            </p>
          )}
          <div className="my-3 flex flex-wrap gap-2">
            {EXAMPLES.map((x) => (
              <button key={x} className="btn-ghost" disabled={busy} onClick={() => ask(x)}>
                {x}
              </button>
            ))}
          </div>
          <form onSubmit={submit} className="flex gap-2">
            <input
              aria-label="Question"
              className="input"
              minLength={2}
              required
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question"
            />
            <button className="btn" disabled={busy}>
              Ask
            </button>
          </form>
        </Card>
        <div className="min-w-0 space-y-4">
          <Card title="Execution trace">
            <Trace steps={last?.trace ?? []} />
          </Card>
          <Card title="Retrieved policy passages">
            {last?.documents.length ? (
              last.documents.map((d) => (
                <div key={d.id} className="mb-3 text-sm">
                  <div className="font-medium text-blue-300">
                    [{d.id}] {d.section}
                  </div>
                  <div className="text-xs text-slate-500">
                    {d.title} · similarity {d.similarity}
                  </div>
                  <p className="text-slate-300">{d.text}</p>
                </div>
              ))
            ) : (
              <p className="text-sm text-slate-500">Nothing retrieved yet.</p>
            )}
          </Card>
        </div>
      </div>
    </Page>
  );
}
