-- Stat-Sheet MVP schema (Phase 1)
-- Canonical DDL for teams, players, games, box_scores

DROP TABLE IF EXISTS box_scores CASCADE;
DROP TABLE IF EXISTS games CASCADE;
DROP TABLE IF EXISTS players CASCADE;
DROP TABLE IF EXISTS teams CASCADE;

CREATE TABLE teams (
    team_id BIGINT PRIMARY KEY,
    team_name VARCHAR(50) NOT NULL,
    abbreviation VARCHAR(3) NOT NULL,
    conference VARCHAR(4) NOT NULL CHECK (conference IN ('East', 'West'))
);

CREATE TABLE players (
    player_id BIGINT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    full_name VARCHAR(100) GENERATED ALWAYS AS (first_name || ' ' || last_name) STORED,
    jersey_number INT,
    player_position VARCHAR(5)
);

CREATE TABLE games (
    game_id BIGINT PRIMARY KEY,
    home_team_id BIGINT NOT NULL REFERENCES teams(team_id),
    away_team_id BIGINT NOT NULL REFERENCES teams(team_id),
    game_date DATE NOT NULL,
    season VARCHAR(9) NOT NULL,
    season_type VARCHAR(20) NOT NULL DEFAULT 'Regular Season',
    CHECK (home_team_id <> away_team_id)
);

CREATE TABLE box_scores (
    game_id BIGINT NOT NULL REFERENCES games(game_id),
    player_id BIGINT NOT NULL REFERENCES players(player_id),
    team_id BIGINT NOT NULL REFERENCES teams(team_id),
    is_home_game BOOLEAN NOT NULL,
    points INT NOT NULL DEFAULT 0 CHECK (points >= 0),
    assists INT NOT NULL DEFAULT 0 CHECK (assists >= 0),
    rebounds INT NOT NULL DEFAULT 0 CHECK (rebounds >= 0),
    steals INT NOT NULL DEFAULT 0 CHECK (steals >= 0),
    blocks INT NOT NULL DEFAULT 0 CHECK (blocks >= 0),
    turnovers INT NOT NULL DEFAULT 0 CHECK (turnovers >= 0),
    minutes_played DECIMAL(5, 2),
    PRIMARY KEY (game_id, player_id)
);

CREATE INDEX idx_players_full_name ON players(full_name);
CREATE INDEX idx_games_date ON games(game_date);
CREATE INDEX idx_games_season ON games(season);
CREATE INDEX idx_box_scores_player ON box_scores(player_id);
CREATE INDEX idx_box_scores_game ON box_scores(game_id);
CREATE INDEX idx_box_scores_team ON box_scores(team_id);
