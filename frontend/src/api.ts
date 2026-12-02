export type PiiFieldType = "email" | "ssn" | "birthdate" | "address" | "full_name";
export type RunMode = "dry" | "live";

export interface LocationMatch {
  datastore_name: string;
  datastore_id: string;
  db_type: string;
  host: string;
  database: string;
  schema_name: string;
  table: string;
  column: string;
  full_location: string;
  matched_tag: string;
  sql_query: string;
  remediation_sql: string;
  row_count: number;
  rows: Record<string, unknown>[];
  error?: string | null;
}

export interface RunReport {
  run_id: string;
  mode: RunMode;
  field: PiiFieldType;
  search_value: string;
  first_name?: string | null;
  last_name?: string | null;
  status: "running" | "completed" | "failed";
  started_at: string;
  completed_at?: string | null;
  datastores_scanned: number;
  locations_matched: number;
  total_rows_found: number;
  matches: LocationMatch[];
  errors: string[];
}

export interface RunSummary {
  storage_key: string;
  run_id: string;
  mode: RunMode;
  field: PiiFieldType;
  search_value: string;
  status: string;
  started_at: string;
  completed_at?: string | null;
  datastores_scanned: number;
  locations_matched: number;
  total_rows_found: number;
}

export interface ConnectionsConfig {
  commvault: {
    api_host: string;
    use_https: boolean;
    account_id: string;
    service_account_id: string;
    service_account_key: string;
  };
  tag_mappings: Record<string, string[]>;
  databases: Record<string, string | number>;
}

function authHeaders(token?: string): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

export async function fetchHealth(): Promise<{ status: string; storage_backend: string; auth_required: boolean }> {
  const res = await fetch("/api/health");
  if (!res.ok) throw new Error("Failed to check backend health");
  return res.json();
}

export async function fetchConfig(token?: string): Promise<ConnectionsConfig> {
  const res = await fetch("/api/config", { headers: authHeaders(token) });
  if (!res.ok) throw new Error(`Failed to load config (${res.status})`);
  return res.json();
}

export async function saveConfig(cfg: ConnectionsConfig, token?: string): Promise<void> {
  const res = await fetch("/api/config", {
    method: "PUT",
    headers: authHeaders(token),
    body: JSON.stringify(cfg),
  });
  if (!res.ok) throw new Error(`Failed to save config (${res.status})`);
}

export async function fetchRuns(mode?: RunMode, token?: string): Promise<RunSummary[]> {
  const qs = mode ? `?mode=${mode}` : "";
  const res = await fetch(`/api/runs${qs}`, { headers: authHeaders(token) });
  if (!res.ok) throw new Error(`Failed to list runs (${res.status})`);
  const data = await res.json();
  return data.runs ?? [];
}

export async function fetchRunDetail(key: string, token?: string): Promise<RunReport> {
  const res = await fetch(`/api/runs/detail?key=${encodeURIComponent(key)}`, { headers: authHeaders(token) });
  if (!res.ok) throw new Error(`Failed to load run detail (${res.status})`);
  return res.json();
}

export interface StreamHandlers {
  onStatus: (msg: string) => void;
  onDatastore: (ds: { datastore_name: string; db_type: string }) => void;
  onMatch: (match: LocationMatch) => void;
  onComplete: (payload: { run_id: string; storage_key: string; report: RunReport }) => void;
  onError: (err: string) => void;
}

export async function startSearchStream(
  payload: {
    field: PiiFieldType;
    value?: string;
    first_name?: string;
    last_name?: string;
    mode: RunMode;
  },
  handlers: StreamHandlers,
  token?: string
): Promise<void> {
  const res = await fetch("/api/search/stream", {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(payload),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Search request failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      let eventType = "message";
      let dataLine = "";
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLine += line.slice(5).trim();
        }
      }
      if (!dataLine) continue;
      const parsed = JSON.parse(dataLine);
      if (eventType === "status") handlers.onStatus(parsed.message);
      else if (eventType === "datastore") handlers.onDatastore(parsed);
      else if (eventType === "match") handlers.onMatch(parsed);
      else if (eventType === "complete") handlers.onComplete(parsed);
      else if (eventType === "error") handlers.onError(parsed.error);
    }
  }
}
