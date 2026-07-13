-- Phase 1 validation: sample aggregation plan (run after seed)
-- Usage: psql -U statsheet -d statsheet -f data/check_query_plan.sql

EXPLAIN ANALYZE
SELECT p.full_name, SUM(b.assists) AS total_assists
FROM box_scores b
JOIN players p ON b.player_id = p.player_id
JOIN games g ON b.game_id = g.game_id
WHERE p.full_name = 'Nikola Jokic' AND g.season = '2023-24'
  AND b.minutes_played > 0
GROUP BY p.full_name;

SELECT indexname, tablename
FROM pg_indexes
WHERE schemaname = 'public'
  AND indexname IN (
    'idx_players_full_name',
    'idx_games_season',
    'idx_box_scores_player'
  )
ORDER BY tablename, indexname;
