from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine, make_url

from app.config import get_settings


def _with_psycopg2_driver(database_url: str) -> URL:
    # DATABASE_URL is shared with scripts that call psycopg2.connect() directly,
    # so it stays a plain libpq URL. SQLAlchemy 2.1 maps a bare postgresql:// to
    # psycopg (v3), which isn't installed, so pin the driver here instead.
    url = make_url(database_url)
    if url.drivername in ("postgresql", "postgres"):
        url = url.set(drivername="postgresql+psycopg2")
    return url


def create_db_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        _with_psycopg2_driver(settings.database_url),
        pool_pre_ping=True,
        future=True,
    )


@contextmanager
def read_only_connection(engine: Engine) -> Iterator[Any]:
    settings = get_settings()
    # postgresql_readonly puts the psycopg2 session in READ ONLY before any
    # transaction begins, so writes are rejected at the driver/DB level even if
    # AST validation is bypassed. SQLAlchemy resets it on return to the pool.
    with engine.connect().execution_options(postgresql_readonly=True) as conn:
        conn.execute(text(f"SET statement_timeout = {settings.statement_timeout_ms}"))
        yield conn


def execute_select(engine: Engine, sql: str, max_rows: int) -> tuple[list[str], list[list[Any]]]:
    with read_only_connection(engine) as conn:
        result = conn.execute(text(sql))
        columns = list(result.keys())
        rows = [list(row) for row in result.fetchmany(max_rows + 1)]
        if len(rows) > max_rows:
            rows = rows[:max_rows]
        return columns, rows
