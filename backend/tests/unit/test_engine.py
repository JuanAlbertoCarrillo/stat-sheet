from app.schemas.prompt_context import EngineAssumptions, ResolvedEntities
from app.services.entity_resolver import EntityResolver, ResolutionResult


class StubLLM:
    def __init__(self, sql: str) -> None:
        self.sql = sql
        self.last_entities: ResolvedEntities | None = None
        self.last_assumptions: EngineAssumptions | None = None

    def generate_sql(
        self,
        query: str,
        *,
        resolved_entities: ResolvedEntities | None = None,
        engine_assumptions: EngineAssumptions | None = None,
    ) -> str:
        self.last_entities = resolved_entities
        self.last_assumptions = engine_assumptions
        return self.sql


def make_engine(resolver: EntityResolver, llm: StubLLM):
    from app.core.engine import QueryEngine

    return QueryEngine(resolver=resolver, llm_client=llm, engine=None)


def test_engine_handles_empty_sql_block():
    from app.core.engine import QueryEngine
    from sqlalchemy import create_engine

    resolver = EntityResolver(
        aliases={},
        player_full_names={"nikola jokic"},
        player_last_names={"jokic"},
        team_names=set(),
        team_abbreviations=set(),
        default_season="2024-25",
    )
    llm = StubLLM("")
    engine = QueryEngine(
        resolver=resolver,
        llm_client=llm,
        engine=create_engine("sqlite:///:memory:"),
    )
    result = engine.run("Nikola Jokic assists in 2023-24")
    assert result.status == "generation_refused"
