from __future__ import annotations

import re
from abc import ABC, abstractmethod

from groq import Groq
from groq import APIConnectionError, APIStatusError, GroqError

from app.config import Settings, get_settings
from app.models.ddl import to_ddl_string
from app.prompts.loader import build_sql_generation_system_prompt
from app.schemas.prompt_context import EngineAssumptions, ResolvedEntities
from app.services.schema_pruner import pruned_ddl_string

SQL_FENCE_PATTERN = re.compile(r"```sql\s*(.*?)```", re.IGNORECASE | re.DOTALL)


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


def extract_sql_block(text: str) -> str | None:
    match = SQL_FENCE_PATTERN.search(text)
    if match:
        return match.group(1).strip()
    stripped = text.strip()
    if stripped.lower().startswith("select"):
        return stripped.rstrip(";")
    return None
