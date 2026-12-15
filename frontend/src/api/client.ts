import type { components } from "./schema";

export type Schemas = components["schemas"];
export type RecordIn = Schemas["RecordIn"];
export type RecordView = Schemas["RecordView"];
export type Reason = Schemas["Reason"];

export interface EntityDetail {
  entity_id: number;
  requested_entity_id: number;
  records: RecordView[];
  history: { record_id: number; from_entity_id: number | null; to_entity_id: number | null; reason: string; at: string }[];
}

export interface VersionInfo {
  api_version: string;
  git_sha: string;
  model: { model_version_id: number; name: string; algorithm: string; created_at: string } | null;
  thresholds: Record<string, number> | null;
}

export type Suggestion = Schemas["Suggestion"];
export type PairExplanation = Schemas["PairExplanation"];
export type Decision = "match" | "review" | "no_match";

export interface Interval {
  precision: [number, number];
  recall: [number, number];
  f1: [number, number];
}
export interface Prf {
  precision: number;
  recall: number;
  f1: number;
  threshold?: number;
}
export interface DevReport {
  records: number;
  candidate_pairs: number;
  thresholds: Record<string, number>;
  blocking: {
    recall: number;
    precision: number;
    candidate_pairs: number;
    true_pairs: number;
    passes: Record<string, { pairs: number; recall: number; precision: number; only_this_pass: number }>;
  };
  E0_exact_match: Prf;
  E1_rules: Prf;
  E2_model_components_only: Prf;
  E2_model_consistent_clusters: Prf;
  ci?: Record<"E0_exact_match" | "E1_rules" | "E2_model_components_only" | "E2_model_consistent_clusters", Interval>;
  curves?: {
    threshold_sweep: { t: number; precision: number; recall: number; f1: number }[];
    pr_curve: { precision: number; recall: number }[];
    reliability: { predicted: number; observed: number; pairs: number }[];
    review_workload: {
      band: [number, number];
      pairs_in_band: number;
      curve: { reviews: number; precision: number; recall: number; f1: number }[];
    };
  };
  error_analysis?: {
    false_positive_pairs: number;
    false_negative_pairs: number;
    true_pairs: number;
    fp_by_lookalike: Record<string, number>;
    fn_by_cause: Record<string, number>;
    fn_by_noise_tag: { tag: string; missed_pairs: number; share_of_misses: number; miss_rate_when_present: number }[];
    fn_by_source_pair: Record<string, number>;
  };
}
export interface Robustness {
  levels: {
    level: string;
    label: string;
    records: number;
    blocking_recall: number;
    E0: number;
    E1: number;
    model: number;
    model_ci: [number, number];
    retrained: number | null;
    retrained_ci: [number, number] | null;
  }[];
}
export interface AiVariant {
  llm: string;
  informed: boolean;
  effort: string;
  pairs: number;
  answered: number;
  unsure: number;
  errors: number;
  accuracy_when_answered: number;
  accuracy_ci: [number, number];
  high_confidence: number;
  accuracy_high_confidence: number;
  error_samples?: string[];
}
export interface AiExperiment {
  band: [number, number];
  pairs_in_band: number;
  truly_same_in_band: number;
  model_only: { accuracy_when_answered: number; accuracy_ci: [number, number]; pairs: number };
  model_only_best_cutoff_in_hindsight: { accuracy: number; cutoff: number };
  variants: Record<string, AiVariant>;
  f1_if_applied_automatically: Record<string, Prf>;
  errors_by_region: { true_pairs_scored_below_band: number; false_pairs_scored_above_band: number };
}
export interface Metrics {
  model: VersionInfo["model"];
  model_metrics: Record<string, unknown> | null;
  dev_report: DevReport | null;
  robustness: Robustness | null;
  ai_experiment: AiExperiment | null;
}

export interface Stats {
  records: number;
  entities: number;
  records_linked: number;
  sources: { source: string; records: number; completeness: Record<string, number> }[];
  entity_sizes: { records: string; entities: number }[];
  link_kinds: Record<string, number>;
  review: { backlog: number; decisions: Record<string, number>; band: [number | null, number | null] };
  assistant: { suggestions: number; decided_by_human_too: number; agreed: number };
  model: VersionInfo["model"];
  thresholds: Record<string, number> | null;
}

export interface ProviderStatus {
  name: string;
  label: string;
  model: string;
  /** Above zero while the provider is skipped after a quota, authentication or rate-limit failure. */
  cooling_down_seconds: number;
}
export interface AssistantStatus {
  enabled: boolean;
  provider?: string | null;
  /** The failover chain, first choice first. */
  providers?: ProviderStatus[];
  copilot_model: string;
  agent_model: string;
  doc_chunks: number;
  tools: { name: string; description: string }[];
  rate_limit_per_minute: number;
}

export type GraphNode = RecordView;
export interface GraphEdge {
  a: number;
  b: number;
  score: number;
  band: Decision;
  decision: { verdict: "same" | "different" | "unsure"; reviewer: string; at: string } | null;
}
export interface EntityGraph {
  entity_id: number;
  total_records: number;
  truncated: boolean;
  nodes: GraphNode[];
  edges: GraphEdge[];
  thresholds: Record<string, number>;
}

export type ChatEvent =
  | { type: "text"; delta: string }
  | { type: "tool_use"; id: string; name: string; input: Record<string, unknown> }
  | { type: "tool_result"; id: string; name: string; ok: boolean; summary: string; output: unknown }
  | { type: "done"; usage: { input_tokens: number; output_tokens: number; tool_calls: number }; model: string }
  | { type: "error"; message: string };
export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export type AuthConfig = Schemas["AuthConfig"];
export type User = Schemas["UserOut"];
export type Login = Schemas["LoginOut"];
export type Role = "viewer" | "reviewer" | "admin";

/** `network`: the request never got an answer. `timeout`: it took longer than the limit. `http`: the server answered with an error. */
export type ErrorKind = "network" | "timeout" | "http";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    /** The server's `X-Request-ID`, quoted to whoever runs the server so the log line can be found. */
    public requestId: string | null = null,
    public kind: ErrorKind = "http",
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** The address of the API. Empty when the UI is served by the API itself (same origin); set VITE_API_BASE when it is hosted apart. */
export const API_BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/+$/, "");
export const apiUrl = (path: string) => `${API_BASE}${path}`;

// The sign-in token (or the shared API token) lives for the browser session only and is never part of the bundle.
const TOKEN_KEY = "api_token";
export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token: string | null) => (token ? sessionStorage.setItem(TOKEN_KEY, token) : sessionStorage.removeItem(TOKEN_KEY));
const authHeaders = (): Record<string, string> => {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
};

/** Fired when the server refuses the credential this browser holds (or none). `detail.hadToken` says which. */
export const authEvents = new EventTarget();

function describeDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {          // FastAPI validation errors: [{ loc: ["body", "dob"], msg: "..." }]
    const parts = detail.map((d) => {
      const where = Array.isArray(d?.loc) ? d.loc.filter((x: unknown) => x !== "body").join(".") : "";
      return where ? `${where}: ${d?.msg ?? "invalid"}` : String(d?.msg ?? "invalid");
    });
    if (parts.length) return parts.join("; ");
  }
  return fallback;
}

async function toApiError(res: Response, wasAuthenticated: boolean): Promise<ApiError> {
  let message = res.statusText || `Request failed (${res.status})`;
  let requestId = res.headers.get("X-Request-ID");
  try {
    const body = await res.json();
    message = describeDetail(body?.detail, message);
    requestId = requestId ?? body?.request_id ?? null;
  } catch {
    /* not JSON: keep the status text */
  }
  if (res.status === 429) {
    const wait = res.headers.get("Retry-After");
    message = `${message}${wait ? ` (try again in ${Math.ceil(Number(wait) / 60)} min)` : ""}`;
  }
  if (res.status === 401 && wasAuthenticated) {
    authEvents.dispatchEvent(new CustomEvent("unauthorized", { detail: { hadToken: !!getToken() } }));
  }
  return new ApiError(res.status, message, requestId);
}

interface SendOptions extends Omit<RequestInit, "headers"> {
  /** Send the credential and treat a 401 as an expired session. False for the sign-in call itself. */
  auth?: boolean;
  timeoutMs?: number;
}

/** One place for every call: base URL, credential, a time limit, and errors that explain themselves. */
async function send(path: string, { auth = true, timeoutMs = 30_000, signal, ...init }: SendOptions = {}): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const onCallerAbort = () => controller.abort();
  signal?.addEventListener("abort", onCallerAbort);
  try {
    const res = await fetch(apiUrl(path), {
      ...init,
      headers: { "Content-Type": "application/json", ...(auth ? authHeaders() : {}) },
      signal: controller.signal,
    });
    if (!res.ok) throw await toApiError(res, auth);
    return res;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    if (signal?.aborted) throw e;          // the caller cancelled: not an error to report
    if (timedOut) throw new ApiError(0, "The server took too long to answer. Try again.", null, "timeout");
    throw new ApiError(0, "Cannot reach the server. Check the connection and try again.", null, "network");
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", onCallerAbort);
  }
}

async function request<T>(path: string, init?: SendOptions): Promise<T> {
  return (await send(path, init)).json() as Promise<T>;
}

const post = (body: unknown, extra: SendOptions = {}): SendOptions => ({ method: "POST", body: JSON.stringify(body), ...extra });

export const api = {
  authConfig: () => request<AuthConfig>("/v1/auth/config", { auth: false }),
  login: (username: string, password: string) => request<Login>("/v1/auth/login", post({ username, password }, { auth: false })),
  me: () => request<User>("/v1/auth/me"),
  match: (record: RecordIn, limit = 10) => request<Schemas["MatchResponse"]>("/v1/match", post({ record, limit })),
  addRecord: (record: RecordIn) => request<Schemas["LinkResponse"]>("/v1/records", post(record)),
  queue: (limit: number, offset: number) =>
    request<Schemas["ReviewQueue"]>(`/v1/review/queue?limit=${limit}&offset=${offset}`),
  decide: (decision: Schemas["DecisionIn"]) => request<{ action: string }>("/v1/review/decisions", post(decision)),
  entity: (id: number) => request<EntityDetail>(`/v1/entities/${id}`),
  version: () => request<VersionInfo>("/version"),
  metrics: () => request<Metrics>("/v1/metrics"),
  stats: () => request<Stats>("/v1/stats"),
  assistantStatus: () => request<AssistantStatus>("/v1/assistant/status"),
  suggest: (a: number, b: number, refresh = false) =>
    request<Suggestion>("/v1/assistant/suggest", post({ record_a: a, record_b: b, refresh })),
  pair: (a: number, b: number) => request<PairExplanation>(`/v1/pairs/${a}/${b}`),
  graph: (entityId: number) => request<EntityGraph>(`/v1/entities/${entityId}/graph`),
};

/** Stream a chat answer: server-sent events over a POST, parsed as they arrive. Resolves when the stream ends. */
export async function chatStream(messages: ChatMessage[], onEvent: (e: ChatEvent) => void, signal?: AbortSignal): Promise<void> {
  const res = await send("/v1/assistant/chat", { ...post({ messages }), signal, timeoutMs: 180_000 });
  if (!res.body) throw new ApiError(res.status, "The server sent no answer.");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const line = chunk.split("\n").find((l) => l.startsWith("data: "));
      if (line) onEvent(JSON.parse(line.slice(6)) as ChatEvent);
    }
  }
}
