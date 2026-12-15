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

export interface AssistantStatus {
  enabled: boolean;
  provider?: string;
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

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

// An access token is only needed when the server was started with API_TOKEN. It is kept for the browser session, never in the bundle.
const TOKEN_KEY = "api_token";
export const authEvents = new EventTarget();
export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token: string | null) => (token ? sessionStorage.setItem(TOKEN_KEY, token) : sessionStorage.removeItem(TOKEN_KEY));
const authHeaders = (): Record<string, string> => {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
};
const noteAuth = (res: Response) => {
  if (res.status === 401) authEvents.dispatchEvent(new Event("required"));
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { "Content-Type": "application/json", ...authHeaders() }, ...init });
  if (!res.ok) {
    noteAuth(res);
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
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
  const res = await fetch("/v1/assistant/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ messages }),
    signal,
  });
  if (!res.ok || !res.body) {
    noteAuth(res);
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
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
