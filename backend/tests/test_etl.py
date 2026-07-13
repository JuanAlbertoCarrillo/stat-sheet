"""ETL fixture integrity tests — run against Postgres with ci_fixture loaded."""

from __future__ import annotations

import os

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


def test_fixture_has_three_seasons(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(DISTINCT season) FROM games")
        assert cur.fetchone()[0] == 3


def test_fixture_trade_spot_check(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(DISTINCT team_id) FROM box_scores
            WHERE player_id = 1627783
            """
        )
        assert cur.fetchone()[0] >= 2


def test_no_playoff_games(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM games WHERE season_type <> 'Regular Season'"
        )
        assert cur.fetchone()[0] == 0


def test_required_indexes_exist(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexname IN (
                'idx_players_full_name',
                'idx_games_season',
                'idx_box_scores_player'
              )
            """
        )
        names = {row[0] for row in cur.fetchall()}
    assert names == {
        "idx_players_full_name",
        "idx_games_season",
        "idx_box_scores_player",
    }


def test_box_score_foreign_keys(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*) FROM box_scores b
            LEFT JOIN games g ON b.game_id = g.game_id
            WHERE g.game_id IS NULL
            """
        )
        assert cur.fetchone()[0] == 0
