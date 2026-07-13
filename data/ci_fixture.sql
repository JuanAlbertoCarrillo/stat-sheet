-- Stat-Sheet CI fixture: synthetic subset for fast CI (no external CSV fetch)
-- Load after data/schema.sql

INSERT INTO teams (team_id, team_name, abbreviation, conference) VALUES
    (1610612743, 'Denver Nuggets', 'DEN', 'West'),
    (1610612761, 'Toronto Raptors', 'TOR', 'East'),
    (1610612754, 'Indiana Pacers', 'IND', 'East'),
    (1610612744, 'Golden State Warriors', 'GSW', 'West'),
    (1610612738, 'Boston Celtics', 'BOS', 'East'),
    (1610612747, 'Los Angeles Lakers', 'LAL', 'West');

INSERT INTO players (player_id, first_name, last_name, jersey_number, player_position) VALUES
    (203999, 'Nikola', 'Jokic', 15, 'C'),
    (1627783, 'Pascal', 'Siakam', 43, 'F'),
    (201939, 'Stephen', 'Curry', 30, 'G'),
    (2544, 'LeBron', 'James', 23, 'F'),
    (203507, 'Joel', 'Embiid', 21, 'C');

-- 2022-23 regular season
INSERT INTO games (game_id, home_team_id, away_team_id, game_date, season, season_type) VALUES
    (22300001, 1610612743, 1610612744, '2022-10-19', '2022-23', 'Regular Season'),
    (22300002, 1610612738, 1610612747, '2022-10-18', '2022-23', 'Regular Season');

-- 2023-24 regular season (includes Siakam trade: TOR then IND)
INSERT INTO games (game_id, home_team_id, away_team_id, game_date, season, season_type) VALUES
    (22301001, 1610612761, 1610612738, '2023-11-10', '2023-24', 'Regular Season'),
    (22301002, 1610612754, 1610612743, '2024-01-20', '2023-24', 'Regular Season'),
    (22301003, 1610612744, 1610612761, '2023-12-01', '2023-24', 'Regular Season');

-- 2024-25 regular season
INSERT INTO games (game_id, home_team_id, away_team_id, game_date, season, season_type) VALUES
    (22302001, 1610612747, 1610612738, '2024-10-22', '2024-25', 'Regular Season'),
    (22302002, 1610612743, 1610612744, '2024-11-02', '2024-25', 'Regular Season');

INSERT INTO box_scores (
    game_id, player_id, team_id, is_home_game,
    points, assists, rebounds, steals, blocks, turnovers, minutes_played
) VALUES
    -- Jokic 2022-23 home
    (22300001, 203999, 1610612743, TRUE, 28, 10, 12, 1, 1, 3, 34.5),
    -- Curry 2022-23 away
    (22300001, 201939, 1610612744, FALSE, 33, 6, 5, 2, 0, 4, 36.0),
    -- LeBron 2022-23
    (22300002, 2544, 1610612747, FALSE, 27, 8, 7, 0, 1, 2, 35.0),
    -- Siakam on Raptors (pre-trade)
    (22301001, 1627783, 1610612761, TRUE, 24, 5, 8, 1, 0, 2, 33.0),
    (22301003, 1627783, 1610612761, FALSE, 18, 4, 6, 0, 1, 1, 31.0),
    -- Siakam on Pacers (post-trade)
    (22301002, 1627783, 1610612754, TRUE, 22, 6, 7, 2, 0, 2, 32.5),
    -- Jokic vs Warriors 2024-25
    (22302002, 203999, 1610612743, TRUE, 30, 12, 14, 1, 2, 2, 37.0),
    -- LeBron 2024-25 home (DNP row with NULL minutes for minutes rule testing)
    (22302001, 2544, 1610612747, TRUE, 0, 0, 0, 0, 0, 0, NULL);
