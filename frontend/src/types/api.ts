export type QueryStatus =
  | "success"
  | "no_results"
  | "unknown_entity"
  | "unsupported_query"
  | "unsafe_sql"
  | "provider_unavailable"
  | "query_timeout"
  | "invalid_request"
  | "generation_refused"
  | "query_error";

export interface QueryRequest {
  query: string;
}

export interface QueryResponse {
  status: QueryStatus;
  columns: string[];
  rows: (string | number | boolean | null)[][];
  sql?: string | null;
  summary?: string | null;
  error?: string | null;
  warning?: string | null;
  latency_ms: number;
}

export const ERROR_STATUSES: QueryStatus[] = [
  "unknown_entity",
  "unsupported_query",
  "unsafe_sql",
  "provider_unavailable",
  "query_timeout",
  "invalid_request",
  "generation_refused",
  "query_error",
];

export function isErrorStatus(status: QueryStatus): boolean {
  return ERROR_STATUSES.includes(status);
}

export const STATUS_LABELS: Record<QueryStatus, string> = {
  success: "Success",
  no_results: "No results",
  unknown_entity: "Unknown entity",
  unsupported_query: "Unsupported",
  unsafe_sql: "Unsafe SQL",
  provider_unavailable: "Provider unavailable",
  query_timeout: "Timeout",
  invalid_request: "Invalid request",
  generation_refused: "Generation refused",
  query_error: "Query error",
};
