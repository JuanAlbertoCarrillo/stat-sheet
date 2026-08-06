from dataclasses import dataclass, field
from typing import Any


@dataclass
class PipelineResult:
    status: str
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    sql: str | None = None
    summary: str | None = None
    error: str | None = None
    warning: str | None = None
    latency_ms: int = 0
