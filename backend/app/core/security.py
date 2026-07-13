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


def validate_read_only_sql(sql: str) -> str:
    """Validate SQL is a single read-only SELECT against allowlisted tables."""
    stripped = sql.strip().rstrip(";")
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

    return stripped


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
