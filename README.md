# Stat-Sheet

> **Ask NBA stats in plain English. Get validated SQL and real answers.**

End-to-end Text-to-SQL over ~94k historical NBA box scores: data pipeline, entity resolution, LLM-generated SQL with safety checks, React UI, benchmark evaluation, and CI.

**Version:** `1.1.0` (1.1 line in progress) · See [CHANGELOG.md](CHANGELOG.md) · MVP baseline: `1.0.0`

## Demo

![Stat-Sheet demo](docs/assets/demo.gif)

Clone the repo, add a Groq API key, run `.\runapp.ps1` — UI at http://localhost:5173. Setup below in [Quick start](#quick-start).

## Overview

Non-technical users ask questions like *"Top 3 Lakers scorers in 2024-25"* and get a results table plus optional generated SQL. The backend resolves player aliases and team names, rejects unsafe queries early, generates read-only SQL via Groq, validates it with `pglast`, and runs it against Postgres with timeouts and row caps.

**Example questions**

- *"Total assists by Nikola Jokic in 2023-24"*
- *"Compare Embiid vs Giannis rebounds in 2023-24"*
- *"Who scored the most points in the 2024 season?"* → `2023-24` with a warning banner
- *"Jokic stats in the 2024 playoffs"* → `unsupported_query` (out of scope)

**In scope:** regular season `2022-23` → `2024-25`, counting stats (points, assists, rebounds, steals, blocks, turnovers, averages, totals, home/away, top-N, comparisons).

**Out of scope:** playoffs, advanced metrics (TS%, usage%), public cloud deploy, auth, charts.

## Results

| Metric | Value |
|--------|-------|
| Live benchmark | **20 / 20** pass ([report](eval/reports/2026-07-12.md)) |
| CI test suite | **46** tests |
| Dataset | 30 teams · 784 players · 3,620 games · 94,505 box scores |
| Median latency | ~3.5s (includes LLM) |

## Architecture

```mermaid
flowchart LR
  UI[React SPA] -->|POST /api/v1/query| API[FastAPI]
  API --> Resolver[Entity resolver]
  Resolver --> LLM[Groq LLM]
  LLM --> Security[pglast + allowlist]
  Security --> DB[(Postgres read-only)]
  DB --> API
  API --> UI
```

1. Validate request (length, control characters)
2. Resolve entities — aliases, teams, seasons, fuzzy player names
3. Prune schema sent to LLM when possible
4. Generate SQL via Groq with structured system prompt
5. Validate SQL AST + allowed tables
6. Execute on read-only connection with timeout and row cap

## Tech stack

| Layer | Choice |
|-------|--------|
| Frontend | React 18, Vite, TypeScript |
| API | FastAPI, CORS, rate limit 20 req/min/IP |
| LLM | Groq — `llama-3.3-70b-versatile` for SQL; `llama-3.1-8b-instant` for result summaries |
| SQL safety | `pglast` AST + 4-table allowlist |
| Database | PostgreSQL 15 (Docker Compose locally) |
| CI | GitHub Actions — schema + fixture + pytest (no Groq key) |

## Database schema

Four tables. Team context for a player comes from `box_scores.team_id`, not `players` (trade-safe).

```sql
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
    points INT NOT NULL DEFAULT 0,
    assists INT NOT NULL DEFAULT 0,
    rebounds INT NOT NULL DEFAULT 0,
    steals INT NOT NULL DEFAULT 0,
    blocks INT NOT NULL DEFAULT 0,
    turnovers INT NOT NULL DEFAULT 0,
    minutes_played DECIMAL(5,2),
    PRIMARY KEY (game_id, player_id)
);
```

Full DDL with indexes: [`data/schema.sql`](data/schema.sql)

- Games played / averages: `minutes_played > 0` only
- Unknown player with no fuzzy match → `unknown_entity`, not an empty table

## Quick start

**Prerequisites:** Python 3.12+, Node 18+, Docker, [Groq API key](https://console.groq.com/), NBA archive CSVs for full seed (`STAT_SHEET_ARCHIVE`)

```bash
# 1. Env
copy .env.example .env          # Windows CMD
copy frontend\.env.example frontend\.env

# 2. Postgres
docker compose up -d

# 3a. Quick smoke test (CI fixture)
psql %DATABASE_URL% -f data/schema.sql
psql %DATABASE_URL% -f data/ci_fixture.sql

# 3b. Full dataset (~94k rows)
pip install -r backend/requirements.txt
python data/seed_pipeline.py --reset

# 4. Run both servers
powershell -ExecutionPolicy Bypass -File .\runapp.ps1   # Windows
# ./runapp.sh                                           # Unix

# 5. Tests
cd backend && python -m pytest -q
```

| Service | URL |
|---------|-----|
| UI | http://localhost:5173 |
| API | http://localhost:8000 |
| Health | http://localhost:8000/health |

## API

`POST /api/v1/query`

```json
{ "query": "Average assists by Jokic in 2024-25" }
```

Statuses include `success`, `no_results`, `unknown_entity`, `unsupported_query`, `unsafe_sql`, `provider_unavailable`, `query_timeout`, `invalid_request`. Full contract: [`SCOPE.md`](SCOPE.md).

## Evaluation

| Layer | What | When |
|-------|------|------|
| CI | Engine, security, API, ETL — no Groq | Every push |
| Live eval | 20 NL questions vs real Groq — pass ≥ 18/20 | Manual |

```bash
python eval/run_live_eval.py
```

Methodology: [`EVALUATION.md`](EVALUATION.md)

## Project layout

```
stat-sheet/
├── backend/          # FastAPI, query engine, entity resolver, tests
├── frontend/         # React UI
├── data/             # schema.sql, ETL, CI fixture, player aliases
├── eval/             # benchmark JSON + live eval script + reports
├── docs/assets/      # demo.gif
├── runapp.ps1        # one-command local dev (Windows)
└── runapp.sh         # one-command local dev (Unix)
```

## Not in this repo

| Path | Reason |
|------|--------|
| `.env` | Secrets |
| `IMPLEMENTATION_PLAN.md`, `Phases_Results/`, `initialIdea/` | Internal planning docs |
| Archive CSV dataset | Too large — set `STAT_SHEET_ARCHIVE` locally |
| `frontend/node_modules/`, `frontend/dist/` | Generated |

## License

Portfolio / educational project. NBA data subject to source terms; logo used for demo UI only.
