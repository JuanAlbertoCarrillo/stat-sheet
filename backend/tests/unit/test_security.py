import pytest

from app.core.security import SecurityError, normalize_generated_sql, validate_read_only_sql


def test_valid_select_passes():
    sql = """
    SELECT p.full_name, SUM(b.assists) AS total_assists
    FROM box_scores b
    JOIN players p ON b.player_id = p.player_id
    JOIN games g ON b.game_id = g.game_id
    WHERE g.season = '2023-24'
    GROUP BY p.full_name
    """
    assert "SELECT" in validate_read_only_sql(sql)


def test_delete_blocked():
    with pytest.raises(SecurityError):
        validate_read_only_sql("DELETE FROM box_scores")


def test_multi_statement_blocked():
    with pytest.raises(SecurityError):
        validate_read_only_sql("SELECT 1; SELECT 2")


def test_disallowed_table_blocked():
    with pytest.raises(SecurityError, match="Disallowed table"):
        validate_read_only_sql("SELECT * FROM secrets")


def test_modifying_cte_blocked():
    sql = """
    WITH deleted AS (
        DELETE FROM box_scores RETURNING *
    )
    SELECT * FROM deleted
    """
    with pytest.raises(SecurityError, match="Data-modifying CTE"):
        validate_read_only_sql(sql)


def test_select_into_blocked():
    with pytest.raises(SecurityError, match="SELECT INTO"):
        validate_read_only_sql("SELECT * INTO tmp FROM players")


def test_player_id_without_full_name_blocked():
    sql = """
    SELECT bs.player_id, SUM(bs.points) AS total_points
    FROM box_scores bs
    JOIN games g ON bs.game_id = g.game_id
    GROUP BY bs.player_id
    ORDER BY total_points DESC
    LIMIT 3
    """
    with pytest.raises(SecurityError, match="full_name"):
        validate_read_only_sql(sql)


def test_player_id_in_where_with_full_name_select_allowed():
    sql = """
    SELECT p.full_name, SUM(bs.points) AS total_points
    FROM box_scores bs
    JOIN players p ON bs.player_id = p.player_id
    WHERE bs.player_id = 1
    GROUP BY p.full_name
    """
    assert "full_name" in validate_read_only_sql(sql)


def test_team_abbreviation_column_rewritten_to_abbreviation():
    sql = """
    SELECT t.team_abbreviation AS team_abbr, SUM(bs.points) AS total_points
    FROM box_scores bs
    JOIN teams t ON bs.team_id = t.team_id
    JOIN games g ON bs.game_id = g.game_id
    WHERE t.team_abbreviation = 'BOS'
    GROUP BY t.team_abbreviation
    """
    normalized = normalize_generated_sql(sql)
    assert "t.abbreviation" in normalized
    assert "t.team_abbreviation" not in normalized
    assert "AS team_abbr" in normalized
    validated = validate_read_only_sql(sql)
    assert "t.abbreviation" in validated
