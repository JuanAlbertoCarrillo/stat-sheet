from typing import Any, Literal

from pydantic import BaseModel, Field

QueryStatus = Literal[
    "success",
    "no_results",
    "unknown_entity",
    "unsupported_query",
    "unsafe_sql",
    "provider_unavailable",
    "query_timeout",
    "invalid_request",
    "generation_refused",
    "query_error",
]


class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    status: QueryStatus
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    sql: str | None = None
    summary: str | None = None
    error: str | None = None
    warning: str | None = None
    latency_ms: int = 0


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
