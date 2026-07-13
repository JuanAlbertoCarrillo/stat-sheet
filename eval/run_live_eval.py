#!/usr/bin/env python3
"""Live model evaluation — 20 benchmark questions through the real pipeline.

Runs each benchmark question against the real Groq model + local Postgres and
grades result equivalence per EVALUATION.md. This is the *model* measurement
layer; it is intentionally NOT part of CI (needs network + GROQ_API_KEY).

Usage (from project root, with .env containing GROQ_API_KEY):

    python eval/run_live_eval.py
    python eval/run_live_eval.py --limit 5        # first 5 questions only
    python eval/run_live_eval.py --no-report      # skip writing the report file

Grading note: benchmark_questions.json ships with expected numeric values as
null (not yet populated), so grading is structural — status, row count,
ordering, and warning/error expectations. When a check's "value" is populated,
exact numeric comparison (with tolerance) is additionally enforced.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))

BENCHMARK_PATH = PROJECT_ROOT / "eval" / "benchmark_questions.json"
REPORTS_DIR = PROJECT_ROOT / "eval" / "reports"


def _find_numeric(row: list) -> float | None:
    for value in row:
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            return float(value)
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def grade(question: dict, result) -> tuple[bool, str]:
    """Return (passed, detail) for one benchmark question."""
    expected_status = question["expected_status"]
    check = question.get("expected_check", {})
    check_type = check.get("type")

    if result.status != expected_status:
        return False, f"status={result.status} (expected {expected_status})"

    if check_type == "error":
        needle = check.get("error_contains")
        if needle and needle.lower() not in (result.error or "").lower():
            return False, f"error missing '{needle}': {result.error!r}"
        return True, f"error status ok ({result.status})"

    # Success-family checks.
    if not result.rows:
        return False, "no rows returned"

    if question.get("expects_warning") and not result.warning:
        return False, "expected a warning banner, got none"

    expected_rows = check.get("row_count")
    if expected_rows is not None and len(result.rows) != expected_rows:
        return False, f"row_count={len(result.rows)} (expected {expected_rows})"

    if check_type == "ordered_rows" and check.get("order") == "desc" and len(result.rows) > 1:
        numeric_first_col = [_find_numeric(r) for r in result.rows]
        if all(v is not None for v in numeric_first_col):
            if numeric_first_col != sorted(numeric_first_col, reverse=True):
                return False, "rows not ordered descending"

    if check_type == "single_aggregate":
        value = _find_numeric(result.rows[0])
        if value is None:
            return False, "no numeric aggregate in first row"
        expected_value = check.get("value")
        if expected_value is not None:
            tol = check.get("tolerance", 0.01)
            if abs(value - float(expected_value)) > tol:
                return False, f"value={value} (expected {expected_value}±{tol})"

    return True, f"ok ({len(result.rows)} row(s))"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Run live model evaluation")
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N questions")
    parser.add_argument("--no-report", action="store_true", help="Do not write a report file")
    args = parser.parse_args()

    from app.core.engine import QueryEngine  # noqa: E402

    benchmark = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    questions = benchmark["questions"]
    if args.limit:
        questions = questions[: args.limit]
    threshold = benchmark.get("pass_threshold", 18)

    engine = QueryEngine()

    rows_report: list[dict] = []
    latencies: list[int] = []
    passed = 0

    for q in questions:
        result = engine.run(q["question"])
        ok, detail = grade(q, result)
        passed += int(ok)
        latencies.append(result.latency_ms)
        rows_report.append(
            {
                "id": q["id"],
                "family": q["family"],
                "question": q["question"],
                "passed": ok,
                "detail": detail,
                "status": result.status,
                "warning": result.warning,
                "latency_ms": result.latency_ms,
                "sql": result.sql,
            }
        )
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] #{q['id']:>2} {q['family']:<16} {detail}")

    total = len(questions)
    median_latency = int(statistics.median(latencies)) if latencies else 0
    max_latency = max(latencies) if latencies else 0
    verdict = "PASS" if passed >= threshold else "FAIL"

    print("=" * 72)
    print(f"RESULT: {passed}/{total} passed (threshold {threshold}) -> {verdict}")
    print(f"Latency: median {median_latency} ms, slowest {max_latency} ms")

    if not args.no_report:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        report_path = REPORTS_DIR / f"{date.today().isoformat()}.md"
        report_path.write_text(_render_report(
            passed=passed,
            total=total,
            threshold=threshold,
            verdict=verdict,
            median_latency=median_latency,
            max_latency=max_latency,
            rows=rows_report,
            model=engine.settings.llm_model,
        ), encoding="utf-8")
        print(f"Report written: {report_path}")

    return 0 if passed >= threshold else 1


def _render_report(
    *,
    passed: int,
    total: int,
    threshold: int,
    verdict: str,
    median_latency: int,
    max_latency: int,
    rows: list[dict],
    model: str,
) -> str:
    lines = [
        f"# Live Evaluation Report — {date.today().isoformat()}",
        "",
        f"**Model:** `{model}`  ",
        f"**Result:** {passed}/{total} passed (threshold {threshold}) — **{verdict}**  ",
        f"**Latency:** median {median_latency} ms, slowest {max_latency} ms",
        "",
        "Grading is structural (status, row count, ordering, warning/error) plus",
        "exact numeric comparison where benchmark `value` is populated.",
        "",
        "| # | Family | Result | Status | Detail | Latency |",
        "|---|--------|--------|--------|--------|---------|",
    ]
    for r in rows:
        mark = "PASS" if r["passed"] else "FAIL"
        detail = (r["detail"] or "").replace("|", "\\|")
        lines.append(
            f"| {r['id']} | {r['family']} | {mark} | {r['status']} | {detail} | {r['latency_ms']} ms |"
        )

    failures = [r for r in rows if not r["passed"]]
    if failures:
        lines += ["", "## Failures — generated SQL", ""]
        for r in failures:
            lines.append(f"### #{r['id']} {r['question']}")
            lines.append(f"- detail: {r['detail']}")
            if r["warning"]:
                lines.append(f"- warning: {r['warning']}")
            if r["sql"]:
                lines.append("")
                lines.append("```sql")
                lines.append(r["sql"])
                lines.append("```")
            lines.append("")

    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
