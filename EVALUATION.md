# Stat-Sheet MVP — Evaluation Methodology

How we measure whether the Text-to-SQL pipeline works — separate from CI infrastructure tests.

---

## Two Test Layers (Do Not Conflate)

### Layer 1 — CI tests (every PR, no network)

Proves the **engine**, not the **model**:

| Test | What it proves |
|------|----------------|
| ETL validation | Data loads correctly into schema |
| Security tests | AST + allowlist blocks unsafe SQL |
| Known SQL → result | Given SQL string, DB returns expected rows |
| API tests | Request/response shapes, error codes |
| LLM parsing mocks | Fence stripping, error handling from fixture JSON |

**CI does NOT measure NL→SQL accuracy.** Mocked LLM fixtures with expected SQL predetermined would fake a 90% score.

**CI data:** Small synthetic fixture in repo (`data/ci_fixture.sql`) — several players, teams, trades, home/away games, 3 seasons. No external CSV download in CI.

### Layer 2 — Live model evaluation (manual / release checklist)

Proves the **model** translates natural language accurately.

| Property | Value |
|----------|-------|
| Question count | 20 benchmark questions |
| Provider | Real Groq (`LLM_MODEL` env var) |
| Comparison | **Result equivalence** — not exact SQL string match |
| Pass threshold | **18 of 20** return expected result set |
| Recording | Save report in repo: `eval/reports/YYYY-MM-DD.md` |
| CI gate | **Not required on every PR** |

---

## Benchmark Question Template (15–20 total)

Define in Phase 0 before coding. Mix easy / medium / hard across the 5 query families:

| # | Family | Example question | Expected check |
|---|--------|------------------|----------------|
| 1 | Player season | Jokic total assists 2023-24 | Single aggregate value |
| 2 | Home/away | Jokic home vs away assists 2024-25 | 2 rows, home > 0 games |
| 3 | Team top-N | Top 3 Lakers scorers 2024-25 | 3 rows, ordered DESC |
| 4 | Comparison | Embiid vs Giannis rebounds 2023-24 | 2 rows |
| 5 | Team aggregate | Celtics total points 2024-25 | 1 aggregate |
| … | … | … | … |

Include at least:
- 2 alias questions (LBJ, Joker)
- 1 ambiguous scope question (expects warning + default season)
- 1 `unknown_entity` question (LeBrun James — expect error, not empty table)
- 1 `unsupported_query` (playoffs or TS%)

---

## Result Equivalence Rules

Two result sets match if:

1. Same column count and compatible types
2. Same row count (unless top-N with ties documented)
3. Numeric columns match within **0.01** tolerance
4. String columns match case-insensitive after trim

Multiple valid SQL statements are acceptable if results match.

---

## Latency Reporting (Not Release Blockers)

20 requests is enough for a portfolio benchmark, **not** production P95.

Report in evaluation report:

- Median latency
- Slowest request
- Fastest request

Do **not** block MVP release on P50 ≤ 800ms or P95 ≤ 2.5s. Record observed values instead.

---

## Evaluation Report Format

```markdown
# Evaluation Report — 2026-07-10

- Model: llama-3.3-70b-versatile (Groq)
- Dataset: Full archive CSV ETL (2022-23 through 2024-25 regular season)
- Result: 18/20 passed (90%)

| # | Question | Pass | Notes |
|---|----------|------|-------|
| 1 | ... | ✅ | |
| 2 | ... | ❌ | Wrong season filter |

Median latency: 620ms | Slowest: 1840ms
```

Commit report to `eval/reports/` on each live eval run.
