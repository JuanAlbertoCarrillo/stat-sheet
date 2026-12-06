"""The engine must use psycopg2 even when DATABASE_URL names no driver."""

from __future__ import annotations

import pytest

from app.database import _with_psycopg2_driver


@pytest.mark.parametrize(
    "raw",
    [
        "postgresql://u:p@localhost:5432/db",
        "postgres://u:p@localhost:5432/db",
    ],
)
def test_bare_url_gets_psycopg2_driver(raw):
    url = _with_psycopg2_driver(raw)
    assert url.drivername == "postgresql+psycopg2"
    assert url.username == "u"
    assert url.password == "p"
    assert url.host == "localhost"
    assert url.port == 5432
    assert url.database == "db"


def test_explicit_driver_is_kept():
    url = _with_psycopg2_driver("postgresql+psycopg://u:p@localhost/db")
    assert url.drivername == "postgresql+psycopg"
