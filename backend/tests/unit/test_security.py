import pytest

from app.core.security import SecurityError, validate_read_only_sql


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
