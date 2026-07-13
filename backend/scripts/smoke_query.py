#!/usr/bin/env python3
"""CLI smoke test for the Phase 2 Text-to-SQL vertical slice."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.engine import QueryEngine, format_result  # noqa: E402

DEFAULT_SMOKE_QUERIES = [
    "Total assists by Nikola Jokic in 2023-24",
    "Joker home vs away assists in 2024-25",
    "Top 3 Lakers scorers in 2024-25",
    "Compare Embiid vs Giannis rebounds in 2023-24",
    "Who scored the most points in the 2024 season?",
]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run Stat-Sheet NL query smoke tests")
    parser.add_argument("query", nargs="?", help="Single natural language query")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run the default 5 Phase 2 smoke queries",
    )
    args = parser.parse_args()

    engine = QueryEngine()

    queries = DEFAULT_SMOKE_QUERIES if args.smoke else [args.query]
    if not queries or queries == [None]:
        parser.error("Provide a query or use --smoke")

    failures = 0
    for query in queries:
        print("=" * 72)
        print(f"QUERY: {query}")
        result = engine.run(query)
        print(format_result(result))
        if result.status not in {"success", "no_results"}:
            failures += 1
        elif result.status == "no_results" and args.smoke:
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
