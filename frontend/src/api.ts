// API 호출 공통 처리: Access Token은 메모리+sessionStorage, Refresh Token은 HttpOnly 쿠키(/api/v1/auth)
const BASE = "/api/v1";
const KEY = "ruka.at";

let accessToken: string | null = sessionStorage.getItem(KEY);

export function setToken(token: string | null) {
  accessToken = token;
  if (token) sessionStorage.setItem(KEY, token);
  else sessionStorage.removeItem(KEY);
}

export function hasToken() {
  return Boolean(accessToken);
}

export class ApiError extends Error {
  status: number;
  code: string;
  field: string | null;
  constructor(status: number, body: { error_detail?: string; code?: string; field?: string | null; detail?: string }) {
    super(body.error_detail || body.detail || "잠시 후 다시 시도해 주세요.");
    this.status = status;
    this.code = body.code || "UNKNOWN";
    this.field = body.field ?? null;
  }
}

let refreshing: Promise<boolean> | null = null;

async function refresh(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${BASE}/auth/token/refresh`, { credentials: "include" });
      if (!res.ok) return false;
      setToken((await res.json()).access_token);
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => (refreshing = null), 0);
    }
  })();
  return refreshing;
}

type Options = { method?: string; body?: unknown; query?: Record<string, string | number | undefined | null> };

export async function api<T>(path: string, opts: Options = {}, retried = false): Promise<T> {
  const qs = opts.query
    ? "?" +
      Object.entries(opts.query)
        .filter(([, v]) => v !== undefined && v !== null && v !== "")
        .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`)
        .join("&")
    : "";
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  const res = await fetch(`${BASE}${path}${qs}`, {
    method: opts.method || "GET",
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    credentials: "include",
  });
  if (res.status === 401 && !retried && !path.startsWith("/auth/")) {
    if (await refresh()) return api<T>(path, opts, true);
    setToken(null);
    window.dispatchEvent(new Event("ruka:logout"));
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

/** 예측 진행 알림(SSE). EventSource는 Authorization 헤더를 못 보내서 fetch 스트림으로 읽는다 */
export async function streamPrediction(
  id: number,
  onEvent: (event: string, data: Record<string, unknown>) => void,
  signal: AbortSignal,
): Promise<void> {
  const res = await fetch(`${BASE}/predictions/${id}/stream`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    credentials: "include",
    signal,
  });
  if (!res.ok || !res.body) throw new ApiError(res.status, {});
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      let event = "message";
      let data = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (data) onEvent(event, JSON.parse(data));
    }
  }
}
