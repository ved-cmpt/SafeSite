/** Same-origin JSON client. Adds the CSRF header and normalises the API error envelope. */

export class ApiError extends Error {
  status: number;
  code: string;
  fieldErrors: Record<string, string>;
  requestId: string;

  constructor(status: number, code: string, message: string, fieldErrors: Record<string, string> = {}, requestId = "") {
    super(message);
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
    this.requestId = requestId;
  }
}

const CSRF_COOKIE = "safesite_csrf";

export function readCookie(name: string): string | null {
  const match = document.cookie.split("; ").find((part) => part.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}

type Query = Record<string, string | number | boolean | null | undefined>;

export function withQuery(path: string, query?: Query): string {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler;
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown; query?: Query; headers?: Record<string, string>; signal?: AbortSignal } = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json", ...options.headers };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    const csrf = readCookie(CSRF_COOKIE);
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }
  let response: Response;
  try {
    response = await fetch(`/api/v1${withQuery(path, options.query)}`, {
      method,
      headers,
      credentials: "same-origin",
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new ApiError(0, "network_error", "Can't reach SafeSite. Check your connection and try again.");
  }
  if (response.status === 204) return undefined as T;
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const data = isJson ? await response.json() : null;
  if (!response.ok) {
    const err = new ApiError(
      response.status,
      data?.code ?? "http_error",
      data?.message ?? "Something went wrong. Please try again.",
      data?.field_errors ?? {},
      data?.request_id ?? "",
    );
    if (response.status === 401 && onUnauthorized) onUnauthorized();
    throw err;
  }
  return data as T;
}

export function isApiError(err: unknown): err is ApiError {
  return err instanceof ApiError;
}

/** Start a demo, retrying while a sleeping free-tier host wakes up. */
export async function startDemoSession<T>(onSlow: () => void, maxWaitMs = 90_000): Promise<T> {
  const started = Date.now();
  const slowTimer = window.setTimeout(onSlow, 2500);
  let delay = 1500;
  try {
    for (;;) {
      try {
        return await api<T>("/demo/sessions", { method: "POST", headers: { "X-Requested-With": "SafeSite" } });
      } catch (err) {
        const retryable = isApiError(err) && (err.status === 0 || err.status === 502 || err.status === 503 || err.status === 504);
        if (!retryable || Date.now() - started > maxWaitMs) throw err;
        onSlow();
        await new Promise((resolve) => window.setTimeout(resolve, delay));
        delay = Math.min(delay * 1.6, 8000);
      }
    }
  } finally {
    window.clearTimeout(slowTimer);
  }
}

export function downloadUrl(path: string, query?: Query): string {
  return `/api/v1${withQuery(path, query)}`;
}
