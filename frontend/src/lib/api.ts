import type {
  AnalyzeResponse,
  DemoResponse,
  EvalsResponse,
  HealthResponse,
  Preferences,
  QueueState,
  RecipesResponse,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  demoAvailable: boolean;
  queuePosition?: number;
  retryAfter?: number;

  constructor(message: string, status: number, extra: Partial<ApiError> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.demoAvailable = extra.demoAvailable ?? false;
    this.queuePosition = extra.queuePosition;
    this.retryAfter = extra.retryAfter;
  }
}

async function request<T>(path: string, init: RequestInit & { timeoutMs?: number } = {}): Promise<T> {
  const { timeoutMs = 180_000, ...rest } = init;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...rest, signal: rest.signal ?? controller.signal });
  } catch (err) {
    const aborted = err instanceof DOMException && err.name === "AbortError";
    throw new ApiError(aborted ? "timeout" : "network", 0, { demoAvailable: true });
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let body: Record<string, unknown> = {};
    try {
      body = await res.json();
    } catch {
      /* non-JSON body */
    }
    const detail = typeof body.detail === "string" ? body.detail : Array.isArray(body.detail) ? "Invalid data." : `Error ${res.status}`;
    throw new ApiError(detail, res.status, {
      demoAvailable: Boolean(body.demo_available) || res.status === 503,
      queuePosition: typeof body.queue_position === "number" ? body.queue_position : undefined,
      retryAfter: Number(res.headers.get("retry-after")) || undefined,
    });
  }
  return (await res.json()) as T;
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>("/api/health", { signal, timeoutMs: 8000 }),
  queue: () => request<QueueState>("/api/queue", { timeoutMs: 4000 }),
  analyze: (file: Blob, filename = "foto.jpg") => {
    const form = new FormData();
    form.append("image", file, filename);
    return request<AnalyzeResponse>("/api/analyze", { method: "POST", body: form });
  },
  recipes: (ingredients: string[], prefs: Preferences) =>
    request<RecipesResponse>("/api/recipes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ingredients, prefs }),
    }),
  demo: () => request<DemoResponse>("/api/demo", { timeoutMs: 10000 }),
  evals: () => request<EvalsResponse>("/api/evals", { timeoutMs: 10000 }),
};

/** Localized title and message for an API error. */
export function describeError(
  err: unknown,
  errors: { titles: Record<string, string>; messages: Record<string, string> },
): { title: string; message: string; status: number; demoAvailable: boolean } {
  const e = err instanceof ApiError ? err : new ApiError("default", -1);
  const queue = e.status === 429 && e.queuePosition != null;
  const key = queue ? "429queue" : String(e.status);
  const title = errors.titles[key] ?? errors.titles.default;
  let message: string;
  if (e.status === 0) message = errors.messages[e.message] ?? errors.messages.network;
  else if (e.status === 429 && !queue)
    message = errors.messages["429"].replace("{min}", String(Math.max(1, Math.round((e.retryAfter ?? 60) / 60))));
  else message = errors.messages[key] ?? errors.messages.default;
  return { title, message, status: e.status, demoAvailable: e.demoAvailable };
}
