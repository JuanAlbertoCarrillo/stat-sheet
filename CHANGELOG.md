# Changelog

All notable changes to **Stat-Sheet** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased] — v1.1 in progress

Work after the initial `1.1.0` tag; will ship in the next **1.1.x** release (not 1.2.0).

### Added

- Natural-language **result summaries**: a fast Groq model writes a short executive blurb above the results table
- API field `summary` on successful queries (nullable; soft-fails if the summary model is unavailable)
- Config: `SUMMARY_LLM_MODEL` (default `llama-3.1-8b-instant`), `ENABLE_RESULT_SUMMARY`, `MAX_SUMMARY_TOKENS`
- Summary prompt rules for top-N coverage (name every player when ≤5 rows) and head-to-head comparison phrasing (“outperformed” / “was better than”)

### Fixed

- Reject unsupported **three-pointers / 3PM** queries as `unsupported_query` (model was inventing metrics and returning `player_id`s)
- Require `players.full_name` in player result sets (block bare `player_id` identity columns)
- Normalize season form `2024-2025` → `2024-25`
- Rewrite LLM hallucination `t.team_abbreviation` → `t.abbreviation` (real column is `teams.abbreviation`)
- `runapp.ps1` no longer treats uvicorn stderr INFO lines as fatal errors

### Notes

- SQL generation still uses `LLM_MODEL` (70B). Summaries use a separate cheap/fast model.
- If summary generation fails, the query still returns `success` with table + SQL.

### Planned (later)

- Public deployment target (optional)
- Expanded live benchmark set
- Advanced metrics (backlog)

---

## [1.1.0] — 2026-08-04

First tagged slice of the 1.1 line (coverage / CI). Feature work above remains **Unreleased** until the next 1.1.x tag.

### Added

- Code coverage via `pytest-cov` (local + CI)
- Coverage configuration in `backend/pyproject.toml` (branch coverage, XML + terminal reports)
- CI artifact upload for `coverage.xml`

### Changed

- GitHub Actions CI now runs on **every push** (all branches) and pull requests
- CI test step reports coverage alongside the pytest suite
- `.gitignore` excludes coverage artifacts (`.coverage`, `coverage.xml`, `htmlcov/`)

### Notes

- Baseline measured coverage on CI fixture suite: ~80% of `backend/app`

---

## [1.0.0] — 2026-07-13

### Added

Initial MVP release (portfolio demo).

**Product**

- Natural-language NBA regular-season queries over historical box scores
- React + TypeScript UI (search, results table, SQL toggle, warnings, example questions)
- FastAPI `POST /api/v1/query` with explicit status codes
- Groq-backed NL→SQL generation with structured prompts
- Entity resolution (aliases, teams, seasons, fuzzy typo matching)
- Schema pruning for LLM prompts
- Read-only SQL safety (`pglast` AST validation, table allowlist, read-only DB role, timeouts, row caps)
- Rate limiting (20 req/min/IP) and LLM token cap

**Data**

- Postgres schema: `teams`, `players`, `games`, `box_scores`
- ETL from archive CSVs for seasons `2022-23` → `2024-25`
- CI fixture dataset for automated tests
- Player alias map

**Quality**

- Automated pytest suite (unit + API + ETL + security)
- Live evaluation harness (20 benchmark questions; 20/20 pass report)
- GitHub Actions CI (Postgres service, schema + fixture, pytest; no Groq key)

**Ops / docs**

- Docker Compose for local Postgres
- `runapp.ps1` / `runapp.sh` one-command local launch
- README, SCOPE, EVALUATION documentation

### Scope limitations (by design)

- Regular season only (no playoffs / preseason / All-Star)
- Counting stats only (no TS%, usage%, OffRtg, three-pointers)
- Local demo only (no public cloud deploy in v1.0.0)

---

## Versioning policy

| Increment | When |
|-----------|------|
| **MAJOR** (`x.0.0`) | Breaking API, schema, or supported-query contract changes |
| **MINOR** (`1.x.0`) | Backward-compatible features, CI/quality hardening, docs that change delivery posture |
| **PATCH** (`1.1.x`) | Bug fixes, dependency patches, small non-breaking corrections |

Current line in progress: **1.1.x**. Tracked in [`VERSION`](VERSION).

[Unreleased]: https://github.com/JuanAlbertoCarrillo/stat-sheet/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/JuanAlbertoCarrillo/stat-sheet/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/JuanAlbertoCarrillo/stat-sheet/releases/tag/v1.0.0
