import type { QueryStatus } from "../types/api";
import { STATUS_LABELS } from "../types/api";

interface StatusBadgeProps {
  status: QueryStatus;
}

type BadgeVariant = "success" | "warning" | "error" | "neutral";

function variantForStatus(status: QueryStatus): BadgeVariant {
  if (status === "success") {
    return "success";
  }
  if (status === "no_results") {
    return "neutral";
  }
  if (
    status === "unknown_entity" ||
    status === "unsupported_query" ||
    status === "unsafe_sql" ||
    status === "provider_unavailable" ||
    status === "query_timeout" ||
    status === "invalid_request" ||
    status === "generation_refused" ||
    status === "query_error"
  ) {
    return "error";
  }
  return "neutral";
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const variant = variantForStatus(status);
  const label = STATUS_LABELS[status] ?? status;

  return (
    <span className={`status-badge status-badge--${variant}`} role="status">
      {label}
    </span>
  );
}
