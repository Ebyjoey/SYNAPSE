import { FormEvent, useState } from "react";
import { api, token } from "../services/api";
import type { User } from "../types";

export default function Login({ onLogin, notice }: { onLogin: (u: User) => void; notice?: string }) {
  const [register, setRegister] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (register) await api("/auth/register", "POST", form);
      const { data } = await api("/auth/login", "POST", { email: form.email, password: form.password });
      token.set(data.access_token);
      onLogin(data.user);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const field = (key: keyof typeof form, label: string, type: string, extra = {}) => (
    <label className="block text-sm">
      {label}
      <input
        className="input mt-1"
        type={type}
        required
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
        {...extra}
      />
    </label>
  );

  return (
    <main className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="glass w-full max-w-sm space-y-4">
        <div>
          <h1 className="bg-gradient-to-r from-blue-400 to-violet-400 bg-clip-text text-3xl font-bold tracking-widest text-transparent">
            SYNAPSE
          </h1>
          <p className="text-sm text-slate-400">Simulated financial intelligence. Synthetic data only.</p>
        </div>
        {notice && <p className="text-sm text-amber-300">{notice}</p>}
        {register && field("name", "Full name", "text", { minLength: 2 })}
        {field("email", "Email", "email")}
        {field("password", "Password", "password", register ? { minLength: 10 } : {})}
        {error && (
          <p role="alert" className="text-sm text-rose-300">
            {error}
          </p>
        )}
        <button className="btn w-full" disabled={busy}>
          {busy ? "Please wait…" : register ? "Create analyst account" : "Sign in"}
        </button>
        <button
          type="button"
          className="w-full cursor-pointer text-sm text-blue-300"
          onClick={() => {
            setRegister(!register);
            setError("");
          }}
        >
          {register ? "I already have an account" : "Register a new account"}
        </button>
      </form>
    </main>
  );
}
