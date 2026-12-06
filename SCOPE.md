# Stat-Sheet MVP — Scope & Data Semantics

Single source of truth for supported behavior, data rules, and API contracts. Supersedes conflicting notes in `initialIdea/`.

---

## Portfolio Goal

> "I built and evaluated a secure natural-language interface for querying historical NBA data."

Not: "I configured eight AWS services before the first query worked."

---

## In Scope (MVP)

### Stats (counting only)

Points, assists, rebounds, steals, blocks, turnovers, games played, per-game averages, totals, home/away splits, top-N rankings, player comparisons.

### Query families (5 patterns)

1. **Player season stat** — e.g., *"Jokic assists per game in 2023-24"*
2. **Home vs away split** — e.g., *"Jokic home vs away assists"*
3. **Team top-N** — e.g., *"Top 5 Lakers scorers in 2024-25"*
4. **Player comparison** — e.g., *"Compare Embiid vs Giannis rebounds in 2023-24"*
5. **Team aggregate** — e.g., *"Total points scored by the Celtics in 2024-25"*

### Coverage

- **League:** NBA regular season only
- **Seasons (fixed snapshot):** `2022-23`, `2023-24`, `2024-25` — not "last three seasons" dynamically
- **UI:** Search, loading, NL result summary, table, plain SQL toggle, assumption warning, 3 example questions
- **Auth:** None (anonymous public demo with rate limit if deployed)

---

## Out of Scope (Backlog)

| Feature | Status |
|---------|--------|
| True Shooting %, Usage %, Offensive Rating, three-pointers / 3PM | **Removed from MVP** — backlog |
| Playoffs, preseason, All-Star | Excluded |
| Multi-sport | Excluded |
| Charts, auth, history, shareable URLs | Excluded |
| AWS / Terraform | **Stretch goal** — after working demo |
| Second LLM provider (Gemini) | **Stretch goal** |
| Schema pruning / vector linking | **Stretch goal** — pass full 4-table schema |
| Fuzzy typo matching ("LeBrun" → LeBron) | **Stretch goal** — typos = `unknown_entity` |
| Shake animation, fake phase ticker, Prism highlighting | Cut from MVP UI |

---

## Data Semantics (Must Define Before ETL)

### Regular season filtering

**Do not infer regular season from dates alone.** Phase 0 confirmed filter on archive CSVs:

- Source column `gameType = 'Regular Season'` (primary MVP source), or
- Legacy Wyatt Walsh sqlite: `season_type = 'Regular Season'` (reference only — not loaded)

ETL loads **regular season games only** into `games`.

### Schema: no `players.team_id`

Team membership for a query comes from **`box_scores.team_id`** joined to the relevant game. Storing most-recent team on `players` causes incorrect LLM joins.

```sql
-- WRONG for historical team queries
WHERE p.team_id = ...

-- CORRECT
JOIN box_scores b ... WHERE b.team_id = ...
```

### Games played rule

> A player-game counts toward averages and totals **only when** a box_score row exists with `minutes_played > 0`.

- DNP / null minutes / zero minutes → exclude from averages (document in ETL)
- Deduplicate source rows; log and skip duplicates in ETL validation

### Year / season interpretation

| User says | Engine interprets |
|-----------|-------------------|
| `"2024-25"` | NBA season `2024-25` |
| `"in 2024"` | Calendar year on `games.game_date` |
| `"2024 season"` | Season ending in 2024 (e.g., `2023-24`) + **warning banner** |

### Player aliases (~10 for MVP)

Start small: LBJ, Joker, Giannis, Embiid, Steph, KD, AD, Bron, King James, The Greek Freak.

**Unknown player** (typo e.g. "LeBrun James") → `unknown_entity` error — **not** a zero-row result.

### Zero-row vs unknown entity

| Case | API status | UI |
|------|------------|-----|
| Valid query, no matching rows | `no_results` | Message only, no table |
| Unresolved player/team/stat | `unknown_entity` | Error with entity name |
| Typo in player name | `unknown_entity` | Not `no_results` |

---

## ETL Source Mapping (Phase 0 — frozen)

**Primary source:** `C:\Codebase\data\DataSets\archive` (CSV)  
**Reference only:** `C:\Codebase\DataSets\nba\nba.sqlite` (deleted 2026-12-04, re-download from Kaggle if needed) (legacy Wyatt Walsh export — do not modify or ETL from)  
**Phase 0 report:** [`Phases_Results/PHASE_0_SUMMARY.md`](Phases_Results/PHASE_0_SUMMARY.md)

### Data source policy

- **ETL reads archive CSVs only** for MVP tables (`teams`, `players`, `games`, `box_scores`).
- **`nba.sqlite` is backup/reference** — useful for cross-checking player/team IDs, not for loading MVP data.
- **Never mix `game_id` across sources** — archive (`22301193`) and Wyatt Walsh sqlite (`0022200001`) use incompatible formats.

### Regular season filter

```sql
-- Archive CSVs (PlayerStatistics.csv, Games.csv)
WHERE gameType = 'Regular Season'
```

Do **not** infer regular season from `gameDateTimeEst` alone. Exclude: `Playoffs`, `Preseason`, `Pre Season`, `All-Star Game`, `Play-in Tournament`, `NBA Cup`, etc.

### Seasons loaded

Fixed snapshot: `2022-23`, `2023-24`, `2024-25` — not computed dynamically.

Season label derived from `gameDateTimeEst`:

```
start_year = year if month >= 10 else year - 1
season     = start_year || '-' || last_two_digits(start_year + 1)
```

### Source → target tables

| MVP table | Primary source (archive) | Notes |
|-----------|--------------------------|-------|
| `teams` | `TeamHistories.csv` + static conference lookup | Conference not in archive — ETL lookup required |
| `players` | `Players.csv` | **No `team_id` on players** |
| `games` | `Games.csv` | MVP seasons + RS filter only |
| `box_scores` | `PlayerStatistics.csv` | Per-game `playerteamId` for trade-safe team context |

### Column mapping (archive → MVP)

| Target | Source |
|--------|--------|
| `teams.team_id` | `teamId` |
| `teams.team_name` | `teamCity` + `teamName` |
| `teams.abbreviation` | `TeamHistories.teamAbbrev` |
| `teams.conference` | Static 30-team lookup in ETL |
| `players.player_id` | `personId` |
| `players.full_name` | `firstName` \|\| ' ' \|\| `lastName` |
| `players.jersey_number` | `Players.jersey AS jersey_number` |
| `players.player_position` | From `Players.guard` / `forward` / `center` flags |
| `games.game_id` | `gameId` |
| `games.home_team_id` | `hometeamId` |
| `games.away_team_id` | `awayteamId` |
| `games.game_date` | date(`gameDateTimeEst`) |
| `games.season` | Derived from `gameDateTimeEst` |
| `games.season_type` | `'Regular Season'` (filtered at ETL) |
| `box_scores.points` | `points` |
| `box_scores.assists` | `assists` |
| `box_scores.rebounds` | `reboundsTotal` |
| `box_scores.steals` | `steals` |
| `box_scores.blocks` | `blocks` |
| `box_scores.turnovers` | `turnovers` |
| `box_scores.minutes_played` | `numMinutes` (parse decimal or `MM:SS`) |
| `box_scores.team_id` | `playerteamId` (trade-safe) |
| `box_scores.is_home_game` | `home` |

### ETL validation rules

1. **Primary source:** archive CSVs only; `nba.sqlite` not loaded into Postgres
2. **Games played:** include in averages/totals only when `minutes_played > 0`
3. **Minutes parsing:** handle decimal and `MM:SS` formats; treat empty as DNP
4. **Dedup:** primary key `(game_id, player_id)`; log and skip duplicates
5. **Trades:** always use `box_scores.team_id` per game — never roster-level team on `players`
6. **Exclude:** playoffs, preseason, All-Star from `games` and `box_scores`

---

## Read-Only SQL (Honest Claim)

Not "100% guaranteed by pglast alone." Three layers:

1. **AST validation (`pglast`):** Single statement; main body is `SELECT`; reject data-modifying CTEs, `SELECT INTO`; allowlist only `teams`, `players`, `games`, `box_scores`
2. **Database permissions:** Dedicated app role with `SELECT` only; `default_transaction_read_only = on`; no table ownership
3. **Resource limits:** Statement timeout (5s), output row cap (100), request length cap (500 chars)

Resume line: *"Enforced read-only SQL via AST validation, table allowlisting, transaction controls, and least-privilege DB permissions."*

---

## API Contract

### `POST /api/v1/query`

**Request:**
```json
{ "query": "Average assists by Jokic in 2024-25" }
```

**Success response:**
```json
{
  "status": "success",
  "columns": ["full_name", "avg_assists"],
  "rows": [["Nikola Jokic", 9.1]],
  "sql": "SELECT ...",
  "summary": "Nikola Jokic averaged 9.1 assists per game in 2024-25.",
  "warning": "Assumed season 2024-25 (most recent).",
  "latency_ms": 842
}
```

**Error response:**
```json
{
  "status": "unknown_entity",
  "columns": [],
  "rows": [],
  "sql": null,
  "error": "Could not resolve player: 'LeBrun James'",
  "warning": null,
  "latency_ms": 12
}
```

### Error codes

| Code | When |
|------|------|
| `success` | Rows returned |
| `no_results` | Valid SQL, empty result set |
| `unknown_entity` | Unresolved player, team, or stat |
| `unsupported_query` | Out of scope (playoffs, advanced stat, wrong sport) |
| `unsafe_sql` | Failed AST / allowlist validation |
| `provider_unavailable` | LLM API down |
| `query_timeout` | Exceeded statement timeout |
| `invalid_request` | Empty query, over length limit |

### Public deployment protection

If deployed publicly: basic rate limit (e.g., 20 req/min/IP) and LLM provider budget cap in env.

---

## Entity Resolver (replaces schema linker)

`entity_resolver.py` — **not** schema pruning:

- Resolve ~10 aliases, team names/abbreviations, supported stat vocabulary
- Flag unsupported requests early
- Pass **full 4-table schema** to LLM every time
- Do **not** strip non-entity words from the user's question
- Input validation: max length, control-character rejection only
