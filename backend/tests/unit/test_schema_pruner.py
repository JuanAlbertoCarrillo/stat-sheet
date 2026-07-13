from app.schemas.prompt_context import ResolvedEntities
from app.services.schema_pruner import pruned_ddl_string, tables_for_query


def test_team_only_query_omits_players_table():
    tables = tables_for_query("Lakers total points in 2024-25")
    assert "teams" in tables
    assert "box_scores" in tables
    assert "games" in tables
    assert "players" not in tables


def test_player_query_includes_players_table():
    entities = ResolvedEntities(player_names=["LeBron James"])
    tables = tables_for_query("LeBron James points in 2024-25", entities)
    assert "players" in tables


def test_team_scorers_query_includes_players_table():
    tables = tables_for_query("Top 5 Lakers scorers in 2024-25")
    assert "players" in tables


def test_pruned_ddl_excludes_unused_tables():
    ddl = pruned_ddl_string("Lakers total points in 2024-25")
    assert "CREATE TABLE teams" in ddl
    assert "CREATE TABLE box_scores" in ddl
    assert "CREATE TABLE players" not in ddl
