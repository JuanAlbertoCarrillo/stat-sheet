#!/usr/bin/env python3
"""Validate Stat-Sheet ETL output in Postgres."""

from __future__ import annotations

import argparse
import os
import sys

import psycopg2

DEFAULT_DATABASE_URL = "postgresql://statsheet:statsheet@localhost:5432/statsheet"
MVP_SEASONS = ("2022-23", "2023-24", "2024-25")
MIN_BOX_SCORES = 20_000
SMALL_TABLE_BOX_SCORES = 1_000
SAMPLE_AGGREGATION_SQL = """
    SELECT p.full_name, SUM(b.assists) AS total_assists
    FROM box_scores b
    JOIN players p ON b.player_id = p.player_id
    JOIN games g ON b.game_id = g.game_id
    WHERE p.full_name = 'Nikola Jokic' AND g.season = '2023-24'
      AND b.minutes_played > 0
    GROUP BY p.full_name
"""
INDEX_PLAN_HINTS = (
    "Index Scan",
    "Bitmap Index Scan",
    "Index Only Scan",
)
REQUIRED_INDEXES = (
    "idx_players_full_name",
    "idx_games_season",
    "idx_box_scores_player",
)


def fetch_one(cur, query: str, params=()):
    cur.execute(query, params)
    return cur.fetchone()[0]


def explain_plan(cur) -> str:
    cur.execute("EXPLAIN ANALYZE " + SAMPLE_AGGREGATION_SQL)
    return "\n".join(row[0] for row in cur.fetchall())


def indexes_present(cur) -> list[str]:
    cur.execute(
        """
        SELECT indexname
        FROM pg_indexes
        WHERE schemaname = 'public'
          AND indexname = ANY(%s)
        """,
        (list(REQUIRED_INDEXES),),
    )
    return [row[0] for row in cur.fetchall()]


def check_explain_uses_indexes(cur, box_scores: int) -> tuple[bool, str, str]:
    """Return (passed, plan, message)."""
    plan = explain_plan(cur)
    present = indexes_present(cur)
    missing = sorted(set(REQUIRED_INDEXES) - set(present))
    if missing:
        return False, plan, f"Missing indexes: {', '.join(missing)}"

    uses_index = any(hint in plan for hint in INDEX_PLAN_HINTS)
    if uses_index:
        return True, plan, "Query plan uses indexes."

    if box_scores < SMALL_TABLE_BOX_SCORES:
        return (
            True,
            plan,
            "Seq Scan on small dataset is acceptable; required indexes exist.",
        )

    return False, plan, "Sample aggregation plan did not use indexes on full dataset."


def validate(conn: psycopg2.extensions.connection, print_plan: bool = False) -> list[str]:
    errors: list[str] = []
    with conn.cursor() as cur:
        teams = fetch_one(cur, "SELECT COUNT(*) FROM teams")
        players = fetch_one(cur, "SELECT COUNT(*) FROM players")
        games = fetch_one(cur, "SELECT COUNT(*) FROM games")
        box_scores = fetch_one(cur, "SELECT COUNT(*) FROM box_scores")

        if teams < 30:
            errors.append(f"Expected at least 30 teams, found {teams}")
        if players < 500:
            errors.append(f"Expected at least 500 players, found {players}")
        if games < 3000:
            errors.append(f"Expected at least 3000 games, found {games}")
        if box_scores < MIN_BOX_SCORES:
            errors.append(f"Expected at least {MIN_BOX_SCORES} box_scores, found {box_scores}")

        bad_seasons = fetch_one(
            cur,
            "SELECT COUNT(*) FROM games WHERE season NOT IN %s",
            (MVP_SEASONS,),
        )
        if bad_seasons:
            errors.append(f"Found {bad_seasons} games outside MVP seasons")

        non_rs = fetch_one(
            cur,
            "SELECT COUNT(*) FROM games WHERE season_type <> 'Regular Season'",
        )
        if non_rs:
            errors.append(f"Found {non_rs} non-regular-season games")

        fk_violations = fetch_one(
            cur,
            """
            SELECT COUNT(*) FROM box_scores b
            LEFT JOIN games g ON b.game_id = g.game_id
            LEFT JOIN players p ON b.player_id = p.player_id
            LEFT JOIN teams t ON b.team_id = t.team_id
            WHERE g.game_id IS NULL OR p.player_id IS NULL OR t.team_id IS NULL
            """,
        )
        if fk_violations:
            errors.append(f"Found {fk_violations} box_score FK violations")

        dupes = fetch_one(
            cur,
            """
            SELECT COUNT(*) FROM (
                SELECT game_id, player_id, COUNT(*) AS c
                FROM box_scores
                GROUP BY game_id, player_id
                HAVING COUNT(*) > 1
            ) d
            """,
        )
        if dupes:
            errors.append(f"Found {dupes} duplicate box_score keys")

        traded_players = fetch_one(
            cur,
            """
            SELECT COUNT(*) FROM (
                SELECT b.player_id, g.season
                FROM box_scores b
                JOIN games g ON b.game_id = g.game_id
                GROUP BY b.player_id, g.season
                HAVING COUNT(DISTINCT b.team_id) >= 2
            ) traded
            """,
        )
        if traded_players < 1:
            errors.append("Trade spot-check failed: no player with 2+ teams in a season")

        ok, plan, message = check_explain_uses_indexes(cur, box_scores)
        if not ok:
            errors.append(message)
        elif print_plan:
            print("EXPLAIN ANALYZE plan:")
            print(plan)
            print(message)

    return errors


def validate_fixture(conn: psycopg2.extensions.connection, print_plan: bool = False) -> list[str]:
    """Relaxed checks for CI fixture subset."""
    errors: list[str] = []
    with conn.cursor() as cur:
        if fetch_one(cur, "SELECT COUNT(*) FROM teams") < 4:
            errors.append("Fixture requires at least 4 teams")
        if fetch_one(cur, "SELECT COUNT(*) FROM box_scores") < 5:
            errors.append("Fixture requires at least 5 box_scores")
        if fetch_one(cur, "SELECT COUNT(DISTINCT season) FROM games") < 3:
            errors.append("Fixture requires 3 seasons")
        siakam = fetch_one(
            cur,
            "SELECT COUNT(DISTINCT team_id) FROM box_scores WHERE player_id = 1627783",
        )
        if siakam < 2:
            errors.append("Fixture trade check failed for Siakam")

        box_scores = fetch_one(cur, "SELECT COUNT(*) FROM box_scores")
        ok, plan, message = check_explain_uses_indexes(cur, box_scores)
        if not ok:
            errors.append(message)
        elif print_plan:
            print("EXPLAIN ANALYZE plan:")
            print(plan)
            print(message)

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Stat-Sheet Postgres ETL")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
    )
    parser.add_argument(
        "--fixture",
        action="store_true",
        help="Use relaxed validation for ci_fixture.sql subset",
    )
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print EXPLAIN ANALYZE plan on success",
    )
    args = parser.parse_args()

    try:
        conn = psycopg2.connect(args.database_url)
    except psycopg2.Error as exc:
        print(f"Database connection failed: {exc}", file=sys.stderr)
        return 1

    try:
        errors = (
            validate_fixture(conn, print_plan=args.print_plan)
            if args.fixture
            else validate(conn, print_plan=args.print_plan)
        )
    finally:
        conn.close()

    if errors:
        print("ETL validation failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("ETL validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
