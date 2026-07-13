"""Validate prompt alignment with SCOPE.md and canonical schema."""

from app.models.ddl import ALLOWED_TABLES, to_ddl_string
from app.prompts.loader import DEFAULT_SQL_PROMPT_PATH, build_sql_generation_system_prompt
from app.schemas.prompt_context import MVP_SEASONS, SUPPORTED_BOX_SCORE_STATS, EngineAssumptions, ResolvedEntities


def test_schema_ddl_matches_mvp_tables():
    ddl = to_ddl_string()
    for table in ALLOWED_TABLES:
        assert f"CREATE TABLE {table}" in ddl
    assert "season_type" in ddl
    assert "is_home_game" in ddl
    assert "minutes_played" in ddl

    players_section = ddl.split("CREATE TABLE players")[1].split("CREATE TABLE games")[0]
    assert "team_id" not in players_section


def test_prompt_template_covers_scope_semantics():
    template = DEFAULT_SQL_PROMPT_PATH.read_text(encoding="utf-8")
    required_phrases = [
        "read-only",
        "box_scores.team_id",
        "players.full_name",
        "minutes_played > 0",
        "is_home_game",
        "calendar_year",
        "supported_seasons",
        "true shooting",
        "empty ```sql code block",
    ]
    for phrase in required_phrases:
        assert phrase in template, f"Missing prompt coverage for: {phrase}"


def test_built_prompt_injects_live_schema_and_assumptions():
    prompt = build_sql_generation_system_prompt(
        schema_ddl=to_ddl_string(),
        resolved_entities=ResolvedEntities(
            player_names=["Nikola Jokic"],
            season="2023-24",
            calendar_year=None,
            result_limit=3,
        ),
        engine_assumptions=EngineAssumptions(maximum_rows=100),
    )
    assert "CREATE TABLE box_scores" in prompt
    assert "season_type VARCHAR(20)" in prompt
    assert "- player_name: Nikola Jokic" in prompt
    assert "- season: 2023-24" in prompt
    assert "- result_limit: 3" in prompt
    assert f"- supported_seasons: {', '.join(MVP_SEASONS)}" in prompt


def test_supported_stats_match_scope():
    scope_stats = {
        "points",
        "assists",
        "rebounds",
        "steals",
        "blocks",
        "turnovers",
        "minutes_played",
    }
    assert set(SUPPORTED_BOX_SCORE_STATS) == scope_stats
