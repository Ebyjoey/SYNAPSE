import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes } from "react-router-dom";
import { useApi } from "./hooks/useApi";
import CaseDetail from "./pages/CaseDetail";
import Cases from "./pages/Cases";
import CommandCenter from "./pages/CommandCenter";
import Evaluation from "./pages/Evaluation";
import Governance from "./pages/Governance";
import Lab from "./pages/Lab";
import Login from "./pages/Login";
import RLLab from "./pages/RLLab";
import Transactions from "./pages/Transactions";
import { api, token } from "./services/api";
import type { Role, User } from "./types";

export const navFor = (role: Role) =>
  [
    ["/", "Command Center"],
    ["/transactions", "Transactions"],
    ["/cases", role === "ANALYST" ? "My Workspace" : "Case Queue"],
    ["/lab", "Investigation Lab"],
    ["/rl", "RL Lab"],
    ["/evaluation", "Evaluation"],
    ...(role === "ANALYST" ? [] : [["/governance", "Governance"]]),
  ] as [string, string][];

function Notifications() {
  const q = useApi<{ id: number; message: string; read: boolean; investigation_id: number | null }[]>(
    "/notifications",
    15000,
  );
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <button className="btn-ghost" aria-expanded={open} onClick={() => setOpen(!open)}>
        Notifications{" "}
        {q.meta?.unread ? (
          <span className="ml-1 rounded-full bg-violet-600 px-1.5 text-xs">{q.meta.unread}</span>
        ) : null}
      </button>
      {open && (
        <div className="glass absolute right-0 z-30 mt-2 max-h-96 w-72 overflow-y-auto bg-slate-900!">
          <button
            className="btn-ghost mb-2"
            disabled={!q.meta?.unread}
            onClick={() => api("/notifications/read", "POST").then(q.reload)}
          >
            Mark all read
          </button>
          {!q.data?.length && <p className="text-sm text-slate-500">You're all caught up.</p>}
          {q.data?.map((n) => (
            <Link
              key={n.id}
              to={n.investigation_id ? `/cases/${n.investigation_id}` : "/"}
              onClick={() => setOpen(false)}
              className={`block border-t border-white/10 py-2 text-sm ${n.read ? "text-slate-500" : ""}`}
            >
              {n.message}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/** Live updates: the server sends ids only, and views refetch through authorised endpoints. */
function useLiveUpdates(user: User | null) {
  useEffect(() => {
    if (!user) return;
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/v1/ws`);
    ws.onopen = () => ws.send(token.get()!);
    ws.onmessage = () => window.dispatchEvent(new Event("server-update"));
    return () => ws.close();
  }, [user]);
}

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(!token.get());
  const [notice, setNotice] = useState("");
  const [menu, setMenu] = useState(false);
  const logout = useCallback((message = "") => {
    token.clear();
    setUser(null);
    setNotice(message);
  }, []);

  useEffect(() => {
    if (token.get())
      api<User>("/auth/me")
        .then((r) => setUser(r.data))
        .catch(() => token.clear())
        .finally(() => setReady(true));
    const expired = () => logout("Your session expired. Please sign in again.");
    window.addEventListener("session-expired", expired);
    return () => window.removeEventListener("session-expired", expired);
  }, [logout]);
  useLiveUpdates(user);

  if (!ready)
    return (
      <p role="status" className="p-8">
        Loading…
      </p>
    );
  if (!user)
    return (
      <Login
        onLogin={(u) => {
          setUser(u);
          setNotice("");
        }}
        notice={notice}
      />
    );
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-4 p-4 lg:flex-row">
      <aside className="glass h-fit lg:sticky lg:top-4 lg:w-52 lg:shrink-0">
        <div className="flex items-center justify-between">
          <span className="font-bold tracking-[0.3em] text-blue-300">SYNAPSE</span>
          <button className="btn-ghost lg:hidden" aria-expanded={menu} onClick={() => setMenu(!menu)}>
            Menu
          </button>
        </div>
        <nav aria-label="Main" className={`mt-4 space-y-1 lg:block ${menu ? "" : "hidden"}`}>
          {navFor(user.role).map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setMenu(false)}
              className={({ isActive }) =>
                `block rounded-lg px-3 py-2 text-sm ${isActive ? "bg-blue-600/30 text-white" : "text-slate-400 hover:bg-white/5"}`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1 space-y-4">
        <div className="flex items-center justify-end gap-3 text-sm">
          <span className="text-slate-400">
            {user.name} · {user.role}
          </span>
          <Notifications />
          <button className="btn-ghost" onClick={() => logout()}>
            Sign out
          </button>
        </div>
        <Routes>
          <Route path="/" element={<CommandCenter />} />
          <Route path="/transactions" element={<Transactions user={user} />} />
          <Route path="/cases" element={<Cases user={user} />} />
          <Route path="/cases/:id" element={<CaseDetail user={user} />} />
          <Route path="/lab" element={<Lab />} />
          <Route path="/rl" element={<RLLab user={user} />} />
          <Route path="/evaluation" element={<Evaluation />} />
          {user.role !== "ANALYST" && <Route path="/governance" element={<Governance user={user} />} />}
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </div>
    </div>
  );
}
