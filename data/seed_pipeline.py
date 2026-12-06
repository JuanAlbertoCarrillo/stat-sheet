#!/usr/bin/env python3
"""Load archive CSVs into local Postgres for Stat-Sheet MVP seasons."""

from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_batch

DEFAULT_ARCHIVE = Path(r"C:\Codebase\data\DataSets\archive")
DEFAULT_DATABASE_URL = "postgresql://statsheet:statsheet@localhost:5432/statsheet"
MVP_SEASONS = {"2022-23", "2023-24", "2024-25"}
REGULAR_SEASON = "Regular Season"

TEAM_METADATA: dict[int, tuple[str, str, str]] = {
    1610612737: ("Atlanta Hawks", "ATL", "East"),
    1610612738: ("Boston Celtics", "BOS", "East"),
    1610612739: ("Cleveland Cavaliers", "CLE", "East"),
    1610612740: ("New Orleans Pelicans", "NOP", "West"),
    1610612741: ("Chicago Bulls", "CHI", "East"),
    1610612742: ("Dallas Mavericks", "DAL", "West"),
    1610612743: ("Denver Nuggets", "DEN", "West"),
    1610612744: ("Golden State Warriors", "GSW", "West"),
    1610612745: ("Houston Rockets", "HOU", "West"),
    1610612746: ("Los Angeles Clippers", "LAC", "West"),
    1610612747: ("Los Angeles Lakers", "LAL", "West"),
    1610612748: ("Miami Heat", "MIA", "East"),
    1610612749: ("Milwaukee Bucks", "MIL", "East"),
    1610612750: ("Minnesota Timberwolves", "MIN", "West"),
    1610612751: ("Brooklyn Nets", "BKN", "East"),
    1610612752: ("New York Knicks", "NYK", "East"),
    1610612753: ("Orlando Magic", "ORL", "East"),
    1610612754: ("Indiana Pacers", "IND", "East"),
    1610612755: ("Philadelphia 76ers", "PHI", "East"),
    1610612756: ("Phoenix Suns", "PHX", "West"),
    1610612757: ("Portland Trail Blazers", "POR", "West"),
    1610612758: ("Sacramento Kings", "SAC", "West"),
    1610612759: ("San Antonio Spurs", "SAS", "West"),
    1610612760: ("Oklahoma City Thunder", "OKC", "West"),
    1610612761: ("Toronto Raptors", "TOR", "East"),
    1610612762: ("Utah Jazz", "UTA", "West"),
    1610612763: ("Memphis Grizzlies", "MEM", "West"),
    1610612764: ("Washington Wizards", "WAS", "East"),
    1610612765: ("Detroit Pistons", "DET", "East"),
    1610612766: ("Charlotte Hornets", "CHA", "East"),
}


def season_from_datetime(value: datetime) -> str:
    start_year = value.year if value.month >= 10 else value.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def parse_minutes(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if ":" in text:
        parts = text.split(":")
        if len(parts) != 2:
            return None
        return Decimal(parts[0]) + Decimal(parts[1]) / Decimal(60)
    return Decimal(text)


def parse_int(raw: str | None, default: int = 0) -> int:
    if raw is None or str(raw).strip() == "":
        return default
    return int(float(raw))


def player_position(row: dict[str, str]) -> str | None:
    guard = parse_int(row.get("guard"))
    forward = parse_int(row.get("forward"))
    center = parse_int(row.get("center"))
    flags = []
    if guard:
        flags.append("G")
    if forward:
        flags.append("F")
    if center:
        flags.append("C")
    return "-".join(flags) if flags else None


def reset_schema(conn: psycopg2.extensions.connection, schema_path: Path) -> None:
    sql = schema_path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def load_players(archive: Path) -> dict[int, tuple[str, str, str | None, int | None]]:
    players: dict[int, tuple[str, str, str | None, int | None]] = {}
    with (archive / "Players.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            player_id = int(row["personId"])
            jersey = row.get("jersey", "").strip()
            players[player_id] = (
                row["firstName"].strip(),
                row["lastName"].strip(),
                player_position(row),
                int(jersey) if jersey.isdigit() else None,
            )
    return players


def iter_games(archive: Path):
    with (archive / "Games.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("gameType") != REGULAR_SEASON:
                continue
            game_dt = datetime.strptime(row["gameDateTimeEst"][:19], "%Y-%m-%d %H:%M:%S")
            season = season_from_datetime(game_dt)
            if season not in MVP_SEASONS:
                continue
            home_id = int(row["hometeamId"])
            away_id = int(row["awayteamId"])
            if home_id not in TEAM_METADATA or away_id not in TEAM_METADATA:
                continue
            yield (
                int(row["gameId"]),
                home_id,
                away_id,
                game_dt.date(),
                season,
                REGULAR_SEASON,
            )


def load_box_scores(archive: Path, valid_game_ids: set[int]) -> tuple[list[tuple], int]:
    rows: list[tuple] = []
    seen: set[tuple[int, int]] = set()
    duplicates = 0
    with (archive / "PlayerStatistics.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("gameType") != REGULAR_SEASON:
                continue
            if not row.get("playerteamId", "").strip():
                continue
            game_dt = datetime.strptime(row["gameDateTimeEst"][:19], "%Y-%m-%d %H:%M:%S")
            season = season_from_datetime(game_dt)
            if season not in MVP_SEASONS:
                continue
            game_id = int(row["gameId"])
            if game_id not in valid_game_ids:
                continue
            player_id = int(row["personId"])
            team_id = int(row["playerteamId"])
            if team_id not in TEAM_METADATA:
                continue
            key = (game_id, player_id)
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            rows.append(
                (
                    game_id,
                    player_id,
                    team_id,
                    row.get("home") == "1",
                    parse_int(row.get("points")),
                    parse_int(row.get("assists")),
                    parse_int(row.get("reboundsTotal")),
                    parse_int(row.get("steals")),
                    parse_int(row.get("blocks")),
                    parse_int(row.get("turnovers")),
                    parse_minutes(row.get("numMinutes")),
                )
            )
    return rows, duplicates


def seed(conn: psycopg2.extensions.connection, archive: Path) -> dict[str, int]:
    players = load_players(archive)
    games = list(iter_games(archive))
    valid_game_ids = {game[0] for game in games}

    team_ids = set()
    for _, home_id, away_id, _, _, _ in games:
        team_ids.add(home_id)
        team_ids.add(away_id)

    box_rows, duplicates = load_box_scores(archive, valid_game_ids)
    player_ids_needed = {row[1] for row in box_rows}
    missing_players = player_ids_needed - set(players.keys())

    stats = {
        "teams": 0,
        "players": 0,
        "games": 0,
        "box_scores": 0,
        "duplicates_skipped": duplicates,
        "missing_players": len(missing_players),
    }

    with conn.cursor() as cur:
        team_batch = [
            (team_id, *TEAM_METADATA[team_id])
            for team_id in sorted(team_ids)
            if team_id in TEAM_METADATA
        ]
        execute_batch(
            cur,
            """
            INSERT INTO teams (team_id, team_name, abbreviation, conference)
            VALUES (%s, %s, %s, %s)
            """,
            team_batch,
            page_size=1000,
        )
        stats["teams"] = len(team_batch)

        player_batch = [
            (player_id, first, last, jersey, position)
            for player_id, (first, last, position, jersey) in players.items()
            if player_id in player_ids_needed
        ]
        execute_batch(
            cur,
            """
            INSERT INTO players (player_id, first_name, last_name, jersey_number, player_position)
            VALUES (%s, %s, %s, %s, %s)
            """,
            player_batch,
            page_size=1000,
        )
        stats["players"] = len(player_batch)

        execute_batch(
            cur,
            """
            INSERT INTO games (game_id, home_team_id, away_team_id, game_date, season, season_type)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            games,
            page_size=1000,
        )
        stats["games"] = len(games)

        execute_batch(
            cur,
            """
            INSERT INTO box_scores (
                game_id, player_id, team_id, is_home_game,
                points, assists, rebounds, steals, blocks, turnovers, minutes_played
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            box_rows,
            page_size=5000,
        )
        stats["box_scores"] = len(box_rows)

    conn.commit()
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Stat-Sheet Postgres from archive CSVs")
    parser.add_argument(
        "--archive",
        type=Path,
        default=Path(os.environ.get("STAT_SHEET_ARCHIVE", DEFAULT_ARCHIVE)),
        help="Path to archive CSV directory",
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
        help="Postgres connection URL",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate schema before loading",
    )
    args = parser.parse_args()

    schema_path = Path(__file__).resolve().parent / "schema.sql"
    if not args.archive.exists():
        print(f"Archive path not found: {args.archive}", file=sys.stderr)
        return 1

    try:
        conn = psycopg2.connect(args.database_url)
    except psycopg2.Error as exc:
        print(f"Database connection failed: {exc}", file=sys.stderr)
        return 1

    try:
        if args.reset:
            print("Resetting schema...")
            reset_schema(conn, schema_path)
        stats = seed(conn, args.archive)
    finally:
        conn.close()

    print("Seed complete:")
    for key, value in stats.items():
        print(f"  {key}: {value:,}" if isinstance(value, int) else f"  {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
