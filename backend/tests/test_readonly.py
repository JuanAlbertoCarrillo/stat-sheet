"""Database-layer read-only enforcement tests.

Proves security layer 2 (transaction controls): even if a write statement
reaches the database through the app's connection helper, the read-only
transaction rejects it. Complements the AST-layer tests in
tests/unit/test_security.py.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import create_db_engine, read_only_connection

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://statsheet:statsheet@localhost:5432/statsheet",
)


@pytest.fixture(scope="module")
def engine():
    eng = create_db_engine()
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        pytest.skip(f"Postgres unavailable: {exc}")
    yield eng
    eng.dispose()


def test_read_only_connection_blocks_insert(engine):
    with pytest.raises(SQLAlchemyError):
        with read_only_connection(engine) as conn:
            conn.execute(
                text(
                    "INSERT INTO teams (team_id, team_name, abbreviation, conference) "
                    "VALUES (999999999, 'Hack United', 'HAK', 'East')"
                )
            )


def test_read_only_connection_blocks_update(engine):
    with pytest.raises(SQLAlchemyError):
        with read_only_connection(engine) as conn:
            conn.execute(text("UPDATE teams SET team_name = 'x'"))


def test_read_only_connection_blocks_delete(engine):
    with pytest.raises(SQLAlchemyError):
        with read_only_connection(engine) as conn:
            conn.execute(text("DELETE FROM box_scores"))


def test_read_only_connection_allows_select(engine):
    with read_only_connection(engine) as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM teams"))
        assert result.scalar() is not None
