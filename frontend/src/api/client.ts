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

export interface Metrics {
  model: VersionInfo["model"];
  model_metrics: Record<string, unknown> | null;
  dev_report: Record<string, unknown> | null;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  if (!res.ok) {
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
};
