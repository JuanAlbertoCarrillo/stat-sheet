from __future__ import annotations

import re

from pglast import parse_sql
from pglast.ast import CommonTableExpr, RangeVar, SelectStmt
from pglast.visitors import Visitor

from app.models.ddl import ALLOWED_TABLES


class SecurityError(Exception):
    """Raised when generated SQL fails AST validation."""


class _TableCollector(Visitor):
    def __init__(self) -> None:
        super().__init__()
        self.tables: set[str] = set()

    def visit_RangeVar(self, ancestors, node: RangeVar) -> None:
        if node.relname:
            self.tables.add(node.relname.lower())


# Common LLM column hallucinations → real schema columns (qualified refs only).
_COLUMN_REWRITE_PATTERNS = (
    (re.compile(r"\b([A-Za-z_][\w]*)\.team_abbreviation\b", re.I), r"\1.abbreviation"),
)


def normalize_generated_sql(sql: str) -> str:
    """Rewrite known invalid column names the model commonly invents."""
    rewritten = sql
    for pattern, replacement in _COLUMN_REWRITE_PATTERNS:
        rewritten = pattern.sub(replacement, rewritten)
    return rewritten


def validate_read_only_sql(sql: str) -> str:
    """Validate SQL is a single read-only SELECT against allowlisted tables."""
    stripped = normalize_generated_sql(sql.strip().rstrip(";"))
    if not stripped:
        raise SecurityError("Empty SQL statement")

    try:
        raw_statements = parse_sql(stripped)
    except Exception as exc:
        raise SecurityError(f"SQL parse error: {exc}") from exc

    if len(raw_statements) != 1:
        raise SecurityError("Only one SQL statement is allowed")

    statement = raw_statements[0].stmt
    if not isinstance(statement, SelectStmt):
        raise SecurityError("Only SELECT statements are allowed")

    if statement.intoClause is not None:
        raise SecurityError("SELECT INTO is not allowed")

    _validate_select_tree(statement)

    collector = _TableCollector()
    collector(statement)

    disallowed = collector.tables - ALLOWED_TABLES
    if disallowed:
        raise SecurityError(f"Disallowed table(s): {', '.join(sorted(disallowed))}")

    _validate_player_identity_columns(stripped)

    return stripped


def _validate_player_identity_columns(sql: str) -> None:
    """Reject result sets that expose player_id without a human-readable name."""
    select_part = re.split(r"\bfrom\b", sql, maxsplit=1, flags=re.I)[0].lower()
    if "player_id" in select_part and "full_name" not in select_part:
        raise SecurityError(
            "Player results must include players.full_name, not only player_id"
        )


def _validate_select_tree(select: SelectStmt) -> None:
    if select.withClause is not None:
        for cte in select.withClause.ctes:
            if not isinstance(cte, CommonTableExpr):
                raise SecurityError("Invalid CTE structure")
            if not isinstance(cte.ctequery, SelectStmt):
                raise SecurityError("Data-modifying CTE is not allowed")
            _validate_select_tree(cte.ctequery)


def contains_mutation_keyword(sql: str) -> bool:
    pattern = re.compile(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b",
        re.IGNORECASE,
    )
    return bool(pattern.search(sql))
