from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Any

from groq import Groq
from groq import APIConnectionError, APIStatusError, GroqError

from app.config import Settings, get_settings
from app.models.ddl import to_ddl_string
from app.prompts.loader import (
    build_sql_generation_system_prompt,
    load_result_summary_system_prompt,
)
from app.schemas.prompt_context import EngineAssumptions, ResolvedEntities
from app.services.schema_pruner import pruned_ddl_string

SQL_FENCE_PATTERN = re.compile(r"```sql\s*(.*?)```", re.IGNORECASE | re.DOTALL)
MAX_SUMMARY_ROWS = 15


class LLMError(Exception):
    """Raised when the LLM provider fails."""


class LLMClient(ABC):
    @abstractmethod
    def generate_sql(
        self,
        query: str,
        *,
        resolved_entities: ResolvedEntities | None = None,
        engine_assumptions: EngineAssumptions | None = None,
    ) -> str:
        raise NotImplementedError

    def generate_result_summary(
        self,
        query: str,
        *,
        columns: list[str],
        rows: list[list[Any]],
    ) -> str | None:
        """Optional NL summary of result rows. Default: skip."""
        return None


class GroqLLMClient(LLMClient):
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.groq_api_key:
            raise LLMError("GROQ_API_KEY is not configured")
        self.client = Groq(api_key=self.settings.groq_api_key)

    def generate_sql(
        self,
        query: str,
        *,
        resolved_entities: ResolvedEntities | None = None,
        engine_assumptions: EngineAssumptions | None = None,
    ) -> str:
        schema_ddl = (
            pruned_ddl_string(query, resolved_entities)
            if self.settings.enable_schema_pruning
            else to_ddl_string()
        )
        try:
            response = self.client.chat.completions.create(
                model=self.settings.llm_model,
                messages=[
                    {
                        "role": "system",
                        "content": self._build_system_prompt(
                            schema_ddl=schema_ddl,
                            resolved_entities=resolved_entities,
                            engine_assumptions=engine_assumptions,
                        ),
                    },
                    {"role": "user", "content": query},
                ],
                temperature=0,
                max_completion_tokens=self.settings.max_completion_tokens,
            )
        except (APIConnectionError, APIStatusError, GroqError) as exc:
            raise LLMError(str(exc)) from exc

        content = response.choices[0].message.content or ""
        sql = extract_sql_block(content)
        if sql is None:
            raise LLMError("LLM did not return a SQL code block")
        return sql

    def generate_result_summary(
        self,
        query: str,
        *,
        columns: list[str],
        rows: list[list[Any]],
    ) -> str | None:
        if not self.settings.enable_result_summary or not columns or not rows:
            return None

        user_prompt = build_summary_user_prompt(query, columns, rows)
        try:
            response = self.client.chat.completions.create(
                model=self.settings.summary_llm_model,
                messages=[
                    {
                        "role": "system",
                        "content": load_result_summary_system_prompt(),
                    },
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_completion_tokens=self.settings.max_summary_tokens,
            )
        except (APIConnectionError, APIStatusError, GroqError) as exc:
            raise LLMError(str(exc)) from exc

        content = (response.choices[0].message.content or "").strip()
        return clean_summary_text(content) or None

    def _build_system_prompt(
        self,
        *,
        schema_ddl: str,
        resolved_entities: ResolvedEntities | None = None,
        engine_assumptions: EngineAssumptions | None = None,
    ) -> str:
        return build_sql_generation_system_prompt(
            schema_ddl=schema_ddl,
            resolved_entities=resolved_entities,
            engine_assumptions=engine_assumptions,
        )


def build_summary_user_prompt(
    query: str,
    columns: list[str],
    rows: list[list[Any]],
    *,
    max_rows: int = MAX_SUMMARY_ROWS,
) -> str:
    header = " | ".join(columns)
    limited = rows[:max_rows]
    body_lines = [" | ".join("" if cell is None else str(cell) for cell in row) for row in limited]
    truncated_note = ""
    if len(rows) > max_rows:
        truncated_note = f"\n(Showing first {max_rows} of {len(rows)} rows.)"

    row_count = len(limited)
    coverage_note = ""
    if row_count <= 5:
        coverage_note = (
            f"\nImportant: the table has {row_count} row(s). "
            "Name every player/entity and their key metric in your summary."
        )
    if _looks_like_comparison(query, row_count):
        coverage_note += (
            "\nThis is a head-to-head comparison. Use natural wording such as "
            '"outperformed", "was better than", "performed better than", or '
            '"had more … than". Do not say "led the comparison" or "followed by".'
        )

    return (
        f"User question: {query}\n\n"
        f"Result table ({row_count} row(s)):\n{header}\n"
        + "\n".join(body_lines)
        + truncated_note
        + coverage_note
    )


def _looks_like_comparison(query: str, row_count: int) -> bool:
    q = query.lower()
    if row_count == 2:
        return True
    return any(token in q for token in ("compare", " vs ", " vs.", "versus"))


def clean_summary_text(text: str) -> str:
    cleaned = text.strip().strip('"').strip("'")
    # Keep at most three sentences (enough for top-3 coverage).
    parts = re.split(r"(?<=[.!?])\s+", cleaned)
    if len(parts) > 3:
        cleaned = " ".join(parts[:3]).strip()
    return cleaned


def extract_sql_block(text: str) -> str | None:
    match = SQL_FENCE_PATTERN.search(text)
    if match:
        return match.group(1).strip()
    stripped = text.strip()
    if stripped.lower().startswith("select"):
        return stripped.rstrip(";")
    return None
