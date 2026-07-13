from __future__ import annotations

from pathlib import Path

from app.schemas.prompt_context import EngineAssumptions, ResolvedEntities

DEFAULT_SQL_PROMPT_PATH = Path(__file__).resolve().parent / "sql_generation_system.md"


def build_sql_generation_system_prompt(
    *,
    schema_ddl: str,
    resolved_entities: ResolvedEntities | None = None,
    engine_assumptions: EngineAssumptions | None = None,
    template_path: Path | None = None,
) -> str:
    path = template_path or DEFAULT_SQL_PROMPT_PATH
    template = path.read_text(encoding="utf-8")

    entities = resolved_entities or ResolvedEntities()
    assumptions = engine_assumptions or EngineAssumptions()

    return template.format(
        schema_ddl=schema_ddl,
        resolved_entities=entities.to_prompt_block(),
        engine_assumptions=assumptions.to_prompt_block(),
    ).strip()
