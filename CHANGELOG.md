# Changelog

All notable changes to **Stat-Sheet** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Planned

- Public deployment target (optional)
- Expanded live benchmark set
- Advanced metrics (backlog)

---

## [1.1.0] — 2026-08-04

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
- No product API or schema changes in this release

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
- Counting stats only (no TS%, usage%, OffRtg)
- Local demo only (no public cloud deploy in v1.0.0)

---

## Versioning policy

| Increment | When |
|-----------|------|
| **MAJOR** (`x.0.0`) | Breaking API, schema, or supported-query contract changes |
| **MINOR** (`1.x.0`) | Backward-compatible features, CI/quality hardening, docs that change delivery posture |
| **PATCH** (`1.1.x`) | Bug fixes, dependency patches, small non-breaking corrections |

Current version is tracked in [`VERSION`](VERSION).

[Unreleased]: https://github.com/JuanAlbertoCarrillo/stat-sheet/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/JuanAlbertoCarrillo/stat-sheet/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/JuanAlbertoCarrillo/stat-sheet/releases/tag/v1.0.0
