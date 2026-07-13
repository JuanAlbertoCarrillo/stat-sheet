"""Known-SQL result tests — deterministic SQL strings against the CI fixture.

These prove the *engine's* data semantics (minutes rule, trade handling via
box_scores.team_id, home/away splits) without invoking the LLM. Expected values
are computed by hand from data/ci_fixture.sql.

Requires a Postgres instance loaded with data/schema.sql + data/ci_fixture.sql.
"""

from __future__ import annotations

import os
from decimal import Decimal

import psycopg2
import pytest

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://statsheet:statsheet@localhost:5432/statsheet",
)


@pytest.fixture(scope="module")
def conn():
    try:
        connection = psycopg2.connect(DATABASE_URL)
    except psycopg2.Error as exc:
        pytest.skip(f"Postgres unavailable: {exc}")
    yield connection
    connection.close()


def _scalar(conn, sql: str, params: tuple = ()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    return row[0] if row else None


def _requires_fixture(conn):
    """Skip when running against the full seeded DB rather than the CI fixture."""
    total_games = _scalar(conn, "SELECT COUNT(*) FROM games")
    if total_games is None or total_games > 100:
        pytest.skip("Not the CI fixture (full DB detected); skipping fixture-value assertions")


def test_player_season_total_assists_minutes_rule(conn):
    """Jokic 2022-23: only one game with minutes > 0 -> 10 assists."""
    _requires_fixture(conn)
    total = _scalar(
        conn,
        """
        SELECT SUM(b.assists)
        FROM box_scores b
        JOIN players p ON b.player_id = p.player_id
        JOIN games g ON b.game_id = g.game_id
        WHERE p.full_name = 'Nikola Jokic'
          AND g.season = '2022-23'
          AND b.minutes_played > 0
        """,
    )
    assert total == 10


def test_traded_player_distinct_teams(conn):
    """Siakam in 2023-24 appears on two teams via box_scores.team_id (trade)."""
    _requires_fixture(conn)
    teams = _scalar(
        conn,
        """
        SELECT COUNT(DISTINCT b.team_id)
        FROM box_scores b
        JOIN players p ON b.player_id = p.player_id
        JOIN games g ON b.game_id = g.game_id
        WHERE p.full_name = 'Pascal Siakam'
          AND g.season = '2023-24'
          AND b.minutes_played > 0
        """,
    )
    assert teams == 2


def test_traded_player_total_points(conn):
    """Siakam 2023-24 total points across both teams: 24 + 18 + 22 = 64."""
    _requires_fixture(conn)
    total = _scalar(
        conn,
        """
        SELECT SUM(b.points)
        FROM box_scores b
        JOIN players p ON b.player_id = p.player_id
        JOIN games g ON b.game_id = g.game_id
        WHERE p.full_name = 'Pascal Siakam'
          AND g.season = '2023-24'
          AND b.minutes_played > 0
        """,
    )
    assert total == 64


def test_games_played_excludes_dnp(conn):
    """LeBron 2024-25 has a single NULL-minutes DNP row -> 0 games played."""
    _requires_fixture(conn)
    games = _scalar(
        conn,
        """
        SELECT COUNT(DISTINCT b.game_id)
        FROM box_scores b
        JOIN players p ON b.player_id = p.player_id
        JOIN games g ON b.game_id = g.game_id
        WHERE p.full_name = 'LeBron James'
          AND g.season = '2024-25'
          AND b.minutes_played > 0
        """,
    )
    assert games == 0


def test_home_away_split(conn):
    """Curry 2022-23 away game -> 33 points on the road, no home rows."""
    _requires_fixture(conn)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT b.is_home_game, SUM(b.points) AS total_points
            FROM box_scores b
            JOIN players p ON b.player_id = p.player_id
            JOIN games g ON b.game_id = g.game_id
            WHERE p.full_name = 'Stephen Curry'
              AND g.season = '2022-23'
              AND b.minutes_played > 0
            GROUP BY b.is_home_game
            ORDER BY b.is_home_game
            """
        )
        rows = cur.fetchall()
    assert rows == [(False, 33)]


def test_average_uses_numeric_cast(conn):
    """Jokic rebounds per game with numeric cast avoids integer division."""
    _requires_fixture(conn)
    avg = _scalar(
        conn,
        """
        SELECT CAST(SUM(b.rebounds) AS NUMERIC) / COUNT(DISTINCT b.game_id)
        FROM box_scores b
        JOIN players p ON b.player_id = p.player_id
        JOIN games g ON b.game_id = g.game_id
        WHERE p.full_name = 'Nikola Jokic'
          AND b.minutes_played > 0
        """,
    )
    # Jokic: 12 rebounds (2022-23) + 14 (2024-25) over 2 games = 13.0
    assert avg == Decimal("13")
