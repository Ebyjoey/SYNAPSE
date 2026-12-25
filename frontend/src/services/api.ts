const TOKEN = "synapse.token";

export const token = {
  get: () => sessionStorage.getItem(TOKEN),
  set: (t: string) => sessionStorage.setItem(TOKEN, t),
  clear: () => sessionStorage.removeItem(TOKEN),
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<{ data: T; meta: any }> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token.get()) headers.Authorization = `Bearer ${token.get()}`;
  const res = await fetch(`/api/v1${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const json = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token.get()) window.dispatchEvent(new Event("session-expired"));
    const fields = json?.error?.details?.map((d: any) => `${d.field}: ${d.message}`).join("; ");
    throw new ApiError(res.status, fields || json?.error?.message || "The server could not be reached");
  }
  return json;
}
