from __future__ import annotations

import time
from typing import Any

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings, get_settings
from app.core.security import SecurityError, validate_read_only_sql
from app.database import create_db_engine, execute_select
from app.schemas.pipeline import PipelineResult
from app.services.entity_resolver import EntityResolver, ResolutionResult
from app.services.llm_client import GroqLLMClient, LLMClient, LLMError


class QueryEngine:
    def __init__(
        self,
        *,
        engine: Engine | None = None,
        resolver: EntityResolver | None = None,
        llm_client: LLMClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.engine = engine or create_db_engine()
        self.resolver = resolver or EntityResolver.from_database(self.engine, self.settings)
        self.llm_client = llm_client or GroqLLMClient(self.settings)

    def run(self, query: str) -> PipelineResult:
        started = time.perf_counter()

        resolution = self.resolver.resolve(query)
        if resolution.status != "ok":
            return self._error_result(resolution, started)

        try:
            llm_query = resolution.normalized_query or query
            sql = self.llm_client.generate_sql(
                llm_query,
                resolved_entities=resolution.resolved_entities,
                engine_assumptions=resolution.engine_assumptions,
            )
            if not sql:
                return PipelineResult(
                    status="generation_refused",
                    error="Model declined to generate SQL for this request",
                    warning=resolution.warning,
                    latency_ms=self._elapsed_ms(started),
                )
            safe_sql = validate_read_only_sql(sql)
            columns, rows = execute_select(
                self.engine,
                safe_sql,
                self.settings.max_result_rows,
            )
        except SecurityError as exc:
            return PipelineResult(
                status="unsafe_sql",
                error=str(exc),
                latency_ms=self._elapsed_ms(started),
            )
        except LLMError as exc:
            return PipelineResult(
                status="provider_unavailable",
                error=str(exc),
                latency_ms=self._elapsed_ms(started),
            )
        except SQLAlchemyError as exc:
            return PipelineResult(
                status="query_error",
                error=str(exc.orig) if getattr(exc, "orig", None) else str(exc),
                sql=safe_sql if "safe_sql" in locals() else None,
                latency_ms=self._elapsed_ms(started),
            )
        except Exception as exc:
            message = str(exc).lower()
            if "timeout" in message or "canceling statement" in message:
                return PipelineResult(
                    status="query_timeout",
                    error="Query exceeded statement timeout",
                    latency_ms=self._elapsed_ms(started),
                )
            raise

        status = "success" if rows else "no_results"
        summary = None
        if status == "success" and self.settings.enable_result_summary:
            summary = self._safe_summary(
                resolution.normalized_query or query,
                columns,
                rows,
            )

        return PipelineResult(
            status=status,
            columns=columns,
            rows=rows,
            sql=safe_sql,
            summary=summary,
            warning=resolution.warning,
            latency_ms=self._elapsed_ms(started),
        )

    def _safe_summary(
        self,
        query: str,
        columns: list[str],
        rows: list[list[Any]],
    ) -> str | None:
        """Best-effort NL summary; never fails the main query."""
        try:
            return self.llm_client.generate_result_summary(
                query,
                columns=columns,
                rows=rows,
            )
        except LLMError:
            return None
        except Exception:
            return None

    def _error_result(self, resolution: ResolutionResult, started: float) -> PipelineResult:
        return PipelineResult(
            status=resolution.status,
            error=resolution.error,
            warning=resolution.warning,
            latency_ms=self._elapsed_ms(started),
        )

    @staticmethod
    def _elapsed_ms(started: float) -> int:
        return int((time.perf_counter() - started) * 1000)


def format_result(result: PipelineResult) -> str:
    lines = [f"status: {result.status}", f"latency_ms: {result.latency_ms}"]
    if result.warning:
        lines.append(f"warning: {result.warning}")
    if result.error:
        lines.append(f"error: {result.error}")
    if result.sql:
        lines.append(f"sql: {result.sql}")
    if result.summary:
        lines.append(f"summary: {result.summary}")
    if result.columns:
        lines.append(f"columns: {result.columns}")
        for row in result.rows[:10]:
            lines.append(f"  {row}")
        if len(result.rows) > 10:
            lines.append(f"  ... ({len(result.rows)} rows total)")
    return "\n".join(lines)
