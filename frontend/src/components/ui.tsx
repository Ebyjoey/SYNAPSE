import { motion } from "framer-motion";
import { createContext, ReactNode, useCallback, useContext, useState } from "react";

export const Card = ({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: ReactNode;
  className?: string;
}) => (
  <motion.section
    initial={{ opacity: 0, y: 8 }}
    animate={{ opacity: 1, y: 0 }}
    className={`glass min-w-0 ${className}`}
  >
    {title && <h2 className="mb-3 text-sm font-semibold tracking-wide text-slate-300">{title}</h2>}
    {children}
  </motion.section>
);

export const Page = ({
  title,
  help,
  actions,
  children,
}: {
  title: string;
  help: string;
  actions?: ReactNode;
  children: ReactNode;
}) => (
  <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="bg-gradient-to-r from-blue-400 to-violet-400 bg-clip-text text-2xl font-bold text-transparent">
          {title}
        </h1>
        <p className="text-sm text-slate-400">{help}</p>
      </div>
      {actions}
    </header>
    {children}
  </div>
);

export const Stat = ({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) => (
  <Card>
    <div className="text-xs tracking-wider text-slate-400 uppercase">{label}</div>
    <div className="mt-1 text-2xl font-semibold text-white">{value}</div>
    {hint && <div className="text-xs text-slate-500">{hint}</div>}
  </Card>
);

const tones: Record<string, string> = {
  HIGH: "bg-rose-500/20 text-rose-300",
  ESCALATED: "bg-rose-500/20 text-rose-300",
  REJECTED: "bg-rose-500/20 text-rose-300",
  MEDIUM: "bg-amber-500/20 text-amber-300",
  PENDING_REVIEW: "bg-amber-500/20 text-amber-300",
  mock: "bg-amber-500/20 text-amber-300",
  LOW: "bg-emerald-500/20 text-emerald-300",
  APPROVED: "bg-emerald-500/20 text-emerald-300",
};
export const Badge = ({ v }: { v: string }) => (
  <span
    className={`rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${tones[v] ?? "bg-blue-500/20 text-blue-300"}`}
  >
    {v.replaceAll("_", " ")}
  </span>
);

/** Handles loading, error and empty states in one place. */
export function Async({
  q,
  empty,
  children,
}: {
  q: { data?: any; error?: string; loading: boolean; reload: () => void };
  empty?: string;
  children: (d: any) => ReactNode;
}) {
  if (q.loading)
    return (
      <div role="status" className="glass animate-pulse text-sm text-slate-400">
        Loading…
      </div>
    );
  if (q.data === undefined)
    return (
      <div role="alert" className="glass text-sm text-rose-300">
        {q.error}{" "}
        <button className="btn-ghost ml-3" onClick={q.reload}>
          Retry
        </button>
      </div>
    );
  if (empty && Array.isArray(q.data) && !q.data.length)
    return <div className="glass text-sm text-slate-400">{empty}</div>;
  return <>{children(q.data)}</>;
}

export const Pager = ({
  page,
  meta,
  set,
}: {
  page: number;
  meta?: { total: number; size: number };
  set: (p: number) => void;
}) => {
  const pages = meta ? Math.max(1, Math.ceil(meta.total / meta.size)) : 1;
  return (
    <div className="mt-3 flex items-center justify-end gap-3 text-sm text-slate-400">
      <span>
        {meta?.total ?? 0} results · page {page} of {pages}
      </span>
      <button className="btn-ghost" disabled={page <= 1} onClick={() => set(page - 1)}>
        Previous
      </button>
      <button className="btn-ghost" disabled={page >= pages} onClick={() => set(page + 1)}>
        Next
      </button>
    </div>
  );
};

export const Trace = ({
  steps,
}: {
  steps: { step: number; agent: string; tool: string; args: unknown; result: unknown }[];
}) =>
  steps.length ? (
    <ol className="space-y-1">
      {steps.map((s) => (
        <li key={s.step}>
          <details className="rounded-lg border border-white/10 px-3 py-1.5 text-sm">
            <summary className="cursor-pointer">
              {s.step}. <span className="text-violet-300">{s.agent}</span> →{" "}
              <code className="text-blue-300">{s.tool}()</code>
            </summary>
            <pre className="mt-2 max-h-56 overflow-auto text-xs whitespace-pre-wrap text-slate-400">
              {JSON.stringify({ args: s.args, result: s.result }, null, 2)}
            </pre>
          </details>
        </li>
      ))}
    </ol>
  ) : (
    <p className="text-sm text-slate-500">No agent steps yet.</p>
  );

type Ctx = {
  toast: (msg: string, bad?: boolean) => void;
  confirm: (msg: string) => Promise<boolean>;
  run: (fn: () => Promise<unknown>, ok: string) => Promise<boolean>;
};
const Feedback = createContext<Ctx>(null!);
export const useFeedback = () => useContext(Feedback);

export function FeedbackProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<{ id: number; msg: string; bad?: boolean }[]>([]);
  const [ask, setAsk] = useState<{ msg: string; done: (v: boolean) => void } | null>(null);
  const toast = useCallback((msg: string, bad?: boolean) => {
    const id = Math.random();
    setToasts((t) => [...t, { id, msg, bad }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
  }, []);
  const confirm = useCallback((msg: string) => new Promise<boolean>((done) => setAsk({ msg, done })), []);
  const run = useCallback(
    async (fn: () => Promise<unknown>, ok: string) => {
      try {
        await fn();
        toast(ok);
        window.dispatchEvent(new Event("server-update"));
        return true;
      } catch (e) {
        toast((e as Error).message, true);
        return false;
      }
    },
    [toast],
  );
  const answer = (v: boolean) => {
    ask?.done(v);
    setAsk(null);
  };
  return (
    <Feedback.Provider value={{ toast, confirm, run }}>
      {children}
      <div aria-live="polite" className="fixed right-4 bottom-4 z-50 space-y-2">
        {toasts.map((t) => (
          <div key={t.id} className={`rounded-lg px-4 py-2 text-sm shadow-lg ${t.bad ? "bg-rose-700" : "bg-blue-700"}`}>
            {t.msg}
          </div>
        ))}
      </div>
      {ask && (
        <div
          className="fixed inset-0 z-40 grid place-items-center bg-black/60 p-4"
          onKeyDown={(e) => e.key === "Escape" && answer(false)}
        >
          <div role="alertdialog" aria-label="Confirm action" className="glass max-w-sm bg-slate-900!">
            <p className="mb-4 text-sm">{ask.msg}</p>
            <div className="flex justify-end gap-2">
              <button className="btn-ghost" autoFocus onClick={() => answer(false)}>
                Cancel
              </button>
              <button className="btn" onClick={() => answer(true)}>
                Confirm
              </button>
            </div>
          </div>
        </div>
      )}
    </Feedback.Provider>
  );
}
