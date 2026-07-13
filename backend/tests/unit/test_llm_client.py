from app.prompts.loader import build_sql_generation_system_prompt
from app.schemas.prompt_context import EngineAssumptions, ResolvedEntities
from app.services.llm_client import extract_sql_block


def test_extract_sql_from_fence():
    text = """
Here is the query:
```sql
SELECT 1;
```
"""
    assert extract_sql_block(text).rstrip(";") == "SELECT 1"


def test_extract_empty_sql_fence():
    assert extract_sql_block("```sql\n\n```") == ""


def test_extract_raw_select():
    assert extract_sql_block("SELECT COUNT(*) FROM players") == "SELECT COUNT(*) FROM players"


def test_build_system_prompt_injects_structured_context():
    prompt = build_sql_generation_system_prompt(
        schema_ddl="CREATE TABLE games (season_type VARCHAR(20));",
        resolved_entities=ResolvedEntities(
            player_names=["Nikola Jokic"],
            season="2024-25",
            result_limit=5,
        ),
        engine_assumptions=EngineAssumptions(
            regular_season_only=True,
            maximum_rows=100,
        ),
    )
    assert "CREATE TABLE games" in prompt
    assert "- player_name: Nikola Jokic" in prompt
    assert "- season: 2024-25" in prompt
    assert "- result_limit: 5" in prompt
    assert "- regular_season_only: true" in prompt
    assert "EXTRACT(YEAR FROM games.game_date)" in prompt
    assert "box_scores.is_home_game" in prompt
