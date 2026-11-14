import { t } from "./i18n";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = null,
  ) {
    super(message);
  }
}

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

function csrfToken(): string | null {
  const m = document.cookie.match(/(?:^|;\s*)fixflow_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : null;
}

export function newCommandId(prefix = "web"): string {
  return `${prefix}-${crypto.randomUUID()}`;
}

type Query = Record<string, string | number | boolean | null | undefined | string[]>;

export function qs(params: Query): string {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => u.append(k, x));
    else u.set(k, String(v));
  }
  const s = u.toString();
  return s ? `?${s}` : "";
}

export async function api<T>(
  path: string,
  init: { method?: string; body?: unknown; form?: FormData; headers?: Record<string, string> } = {},
): Promise<T> {
  const method = init.method ?? (init.body !== undefined || init.form ? "POST" : "GET");
  const headers: Record<string, string> = { Accept: "application/json", ...init.headers };
  if (!SAFE.has(method)) {
    const csrf = csrfToken();
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }
  let body: BodyInit | undefined;
  if (init.form) body = init.form;
  else if (init.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(init.body);
  }
  let res: Response;
  try {
    res = await fetch(`/api/v1${path}`, { method, headers, body, credentials: "same-origin", cache: "no-store" });
  } catch {
    throw new ApiError(0, "network_error", t("Cannot reach the server. Check your connection and try again."));
  }
  if (res.status === 204) return undefined as T;
  const data: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    const e = (data ?? {}) as { code?: string; message?: string; details?: unknown };
    throw new ApiError(res.status, e.code ?? "error", e.message ?? `Request failed (${res.status})`, e.details);
  }
  return data as T;
}

export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    const d = e.details as { reasons?: string[]; field?: string } | Array<{ loc: string[]; msg: string }> | null;
    const message = t(e.message);
    if (Array.isArray(d)) return `${message}: ${d.map((x) => `${x.loc.slice(1).join(".")} — ${x.msg}`).join("; ")}`;
    if (d && "reasons" in d && d.reasons) return `${message}: ${d.reasons.map((r) => t(r.replaceAll("_", " "))).join(", ")}`;
    if (d && "field" in d && d.field) return `${message} (${d.field})`;
    return message;
  }
  return e instanceof Error ? e.message : "Unexpected error";
}

export function fieldErrors(e: unknown): Record<string, string> {
  if (!(e instanceof ApiError) || !Array.isArray(e.details)) return {};
  const out: Record<string, string> = {};
  for (const x of e.details as Array<{ loc: (string | number)[]; msg: string }>) {
    const key = String(x.loc[x.loc.length - 1]);
    out[key] = x.msg;
  }
  return out;
}
