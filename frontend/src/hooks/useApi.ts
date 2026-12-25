import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../services/api";

/** Fetches `path`, refetching when it changes, when the server pushes an update, or every `poll` ms. */
export function useApi<T = any>(path: string, poll = 0) {
  const [state, set] = useState<{ data?: T; meta?: any; error?: string; loading: boolean }>({ loading: true });
  const latest = useRef(0);

  const reload = useCallback(async () => {
    const mine = ++latest.current;
    try {
      const res = await api<T>(path);
      if (mine === latest.current) set({ data: res.data, meta: res.meta, loading: false });
    } catch (e) {
      if (mine === latest.current) set((s) => ({ ...s, error: (e as Error).message, loading: false }));
    }
  }, [path]);

  useEffect(() => {
    set({ loading: true });
    reload();
    window.addEventListener("server-update", reload);
    const timer = poll ? setInterval(reload, poll) : undefined;
    return () => {
      window.removeEventListener("server-update", reload);
      if (timer) clearInterval(timer);
    };
  }, [reload, poll]);

  return { ...state, reload };
}
