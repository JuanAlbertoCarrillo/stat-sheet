import { useCallback, useState } from "react";

import type { QueryResponse } from "../types/api";

const API_BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export interface SearchPipelineState {
  loading: boolean;
  result: QueryResponse | null;
  networkError: string | null;
}

export function useSearchPipeline() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [networkError, setNetworkError] = useState<string | null>(null);

  const search = useCallback(async (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) {
      return;
    }

    setLoading(true);
    setNetworkError(null);
    setResult(null);

    try {
      const response = await fetch(`${API_BASE}/api/v1/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: trimmed }),
      });

      if (!response.ok) {
        let message = `Request failed (${response.status})`;
        try {
          const body = (await response.json()) as { detail?: string; error?: string };
          message = body.error ?? body.detail ?? message;
        } catch {
          // keep default message
        }
        setNetworkError(message);
        return;
      }

      const data = (await response.json()) as QueryResponse;
      setResult(data);
    } catch (err) {
      const message =
        err instanceof TypeError
          ? "Could not reach the API. Is the backend running on port 8000?"
          : err instanceof Error
            ? err.message
            : "An unexpected error occurred";
      setNetworkError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  const reset = useCallback(() => {
    setResult(null);
    setNetworkError(null);
    setLoading(false);
  }, []);

  return { loading, result, networkError, search, reset };
}
