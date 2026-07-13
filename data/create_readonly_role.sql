-- Least-privilege application role for Stat-Sheet (security layer 2).
--
-- The app connects as this role in production/deploy so that, even if AST
-- validation is bypassed, the database itself refuses any write. Run once as a
-- superuser against the statsheet database, then point DATABASE_URL at this role.
--
--   psql "postgresql://<superuser>@localhost:5432/statsheet" -f data/create_readonly_role.sql
--
-- Set a real password before running outside local dev.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'statsheet_app') THEN
        CREATE ROLE statsheet_app LOGIN PASSWORD 'change_me_readonly';
    END IF;
END
$$;

-- Connect + schema usage only; no ownership.
GRANT CONNECT ON DATABASE statsheet TO statsheet_app;
GRANT USAGE ON SCHEMA public TO statsheet_app;

-- SELECT only on the four MVP tables.
GRANT SELECT ON teams, players, games, box_scores TO statsheet_app;

-- Ensure no write privileges leak in via defaults on future objects.
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON TABLES FROM statsheet_app;

-- Belt-and-suspenders: force read-only transactions for this role.
ALTER ROLE statsheet_app SET default_transaction_read_only = on;
ALTER ROLE statsheet_app SET statement_timeout = '5s';
