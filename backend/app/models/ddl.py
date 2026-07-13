from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Computed,
    Date,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
)

metadata = MetaData()

teams = Table(
    "teams",
    metadata,
    Column("team_id", BigInteger, primary_key=True),
    Column("team_name", String(50), nullable=False),
    Column("abbreviation", String(3), nullable=False),
    Column("conference", String(4), nullable=False),
    CheckConstraint("conference IN ('East', 'West')", name="teams_conference_check"),
)

players = Table(
    "players",
    metadata,
    Column("player_id", BigInteger, primary_key=True),
    Column("first_name", String(50), nullable=False),
    Column("last_name", String(50), nullable=False),
    Column(
        "full_name",
        String(100),
        Computed("first_name || ' ' || last_name", persisted=True),
        nullable=False,
    ),
    Column("jersey_number", Integer),
    Column("player_position", String(5)),
)

games = Table(
    "games",
    metadata,
    Column("game_id", BigInteger, primary_key=True),
    Column("home_team_id", BigInteger, ForeignKey("teams.team_id"), nullable=False),
    Column("away_team_id", BigInteger, ForeignKey("teams.team_id"), nullable=False),
    Column("game_date", Date, nullable=False),
    Column("season", String(9), nullable=False),
    Column("season_type", String(20), nullable=False, server_default="Regular Season"),
    CheckConstraint("home_team_id <> away_team_id", name="games_teams_distinct"),
)

box_scores = Table(
    "box_scores",
    metadata,
    Column("game_id", BigInteger, ForeignKey("games.game_id"), primary_key=True),
    Column("player_id", BigInteger, ForeignKey("players.player_id"), primary_key=True),
    Column("team_id", BigInteger, ForeignKey("teams.team_id"), nullable=False),
    Column("is_home_game", Boolean, nullable=False),
    Column("points", Integer, nullable=False, server_default="0"),
    Column("assists", Integer, nullable=False, server_default="0"),
    Column("rebounds", Integer, nullable=False, server_default="0"),
    Column("steals", Integer, nullable=False, server_default="0"),
    Column("blocks", Integer, nullable=False, server_default="0"),
    Column("turnovers", Integer, nullable=False, server_default="0"),
    Column("minutes_played", Numeric(5, 2)),
)

ALLOWED_TABLES = frozenset({"teams", "players", "games", "box_scores"})

TABLE_DDL: dict[str, str] = {
    "teams": """CREATE TABLE teams (
    team_id BIGINT PRIMARY KEY,
    team_name VARCHAR(50) NOT NULL,
    abbreviation VARCHAR(3) NOT NULL,
    conference VARCHAR(4) NOT NULL CHECK (conference IN ('East', 'West'))
)""",
    "players": """CREATE TABLE players (
    player_id BIGINT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    full_name VARCHAR(100) GENERATED ALWAYS AS (first_name || ' ' || last_name) STORED,
    jersey_number INT,
    player_position VARCHAR(5)
)""",
    "games": """CREATE TABLE games (
    game_id BIGINT PRIMARY KEY,
    home_team_id BIGINT NOT NULL REFERENCES teams(team_id),
    away_team_id BIGINT NOT NULL REFERENCES teams(team_id),
    game_date DATE NOT NULL,
    season VARCHAR(9) NOT NULL,
    season_type VARCHAR(20) NOT NULL DEFAULT 'Regular Season',
    CHECK (home_team_id <> away_team_id)
)""",
    "box_scores": """CREATE TABLE box_scores (
    game_id BIGINT NOT NULL REFERENCES games(game_id),
    player_id BIGINT NOT NULL REFERENCES players(player_id),
    team_id BIGINT NOT NULL REFERENCES teams(team_id),
    is_home_game BOOLEAN NOT NULL,
    points INT NOT NULL DEFAULT 0,
    assists INT NOT NULL DEFAULT 0,
    rebounds INT NOT NULL DEFAULT 0,
    steals INT NOT NULL DEFAULT 0,
    blocks INT NOT NULL DEFAULT 0,
    turnovers INT NOT NULL DEFAULT 0,
    minutes_played DECIMAL(5,2),
    PRIMARY KEY (game_id, player_id)
)""",
}


def to_ddl_string(tables: frozenset[str] | set[str] | None = None) -> str:
    """Return CREATE TABLE DDL for LLM prompts, optionally pruned to a table subset."""
    selected = ALLOWED_TABLES if tables is None else frozenset(tables) & ALLOWED_TABLES
    order = ("teams", "players", "games", "box_scores")
    return "\n\n".join(TABLE_DDL[name] for name in order if name in selected)
