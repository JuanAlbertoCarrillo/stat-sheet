import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.engine import QueryEngine
from app.main import app, get_query_engine
from app.services.entity_resolver import EntityResolver


class NoOpLLM:
    def generate_sql(self, *args, **kwargs) -> str:
        raise RuntimeError("LLM should not be called for resolver-only error paths")


def make_test_resolver() -> EntityResolver:
    return EntityResolver(
        aliases={
            "Joker": "Nikola Jokic",
            "LBJ": "LeBron James",
            "Embiid": "Joel Embiid",
            "Giannis": "Giannis Antetokounmpo",
        },
        player_full_names={"Nikola Jokic", "LeBron James", "Joel Embiid", "Giannis Antetokounmpo"},
        player_last_names={"jokic", "james", "embiid", "antetokounmpo"},
        team_names={"Los Angeles Lakers", "Boston Celtics"},
        team_abbreviations={"LAL", "BOS"},
        default_season="2024-25",
    )


def make_test_engine() -> QueryEngine:
    return QueryEngine(
        resolver=make_test_resolver(),
        llm_client=NoOpLLM(),
        engine=None,
    )


@pytest.fixture
def api_client() -> TestClient:
    app.dependency_overrides[get_query_engine] = make_test_engine
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
