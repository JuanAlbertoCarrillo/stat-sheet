from app.services.llm_client import (
    LLMError,
    build_summary_user_prompt,
    clean_summary_text,
)


def test_build_summary_user_prompt_includes_question_and_table():
    prompt = build_summary_user_prompt(
        "Top scorers",
        ["player", "points"],
        [["LeBron James", 30], ["Anthony Davis", 25], ["Austin Reaves", 20]],
    )
    assert "User question: Top scorers" in prompt
    assert "player | points" in prompt
    assert "LeBron James | 30" in prompt
    assert "Name every player/entity" in prompt
    assert "3 row(s)" in prompt


def test_build_summary_user_prompt_flags_comparisons():
    prompt = build_summary_user_prompt(
        "Compare Embiid vs Giannis rebounds in 2023-24",
        ["player", "rebounds"],
        [["Giannis Antetokounmpo", 788], ["Joel Embiid", 382]],
    )
    assert "head-to-head comparison" in prompt
    assert "outperformed" in prompt
    assert 'Do not say "led the comparison"' in prompt


def test_build_summary_user_prompt_truncates_rows():
    rows = [[f"P{i}", i] for i in range(20)]
    prompt = build_summary_user_prompt("Q", ["name", "n"], rows, max_rows=5)
    assert "P0 | 0" in prompt
    assert "P4 | 4" in prompt
    assert "P5 | 5" not in prompt
    assert "Showing first 5 of 20 rows" in prompt


def test_clean_summary_text_limits_to_three_sentences():
    text = "First. Second. Third. Fourth should go."
    assert clean_summary_text(text) == "First. Second. Third."


def test_engine_summary_failure_does_not_break_success(monkeypatch):
    from app.config import Settings
    from app.core.engine import QueryEngine
    from app.services.entity_resolver import EntityResolver

    class SqlThenFailSummary:
        def generate_sql(self, *args, **kwargs) -> str:
            return "SELECT 1"

        def generate_result_summary(self, *args, **kwargs) -> str:
            raise LLMError("summary model down")

    settings = Settings(
        enable_result_summary=True,
        enable_fuzzy_matching=False,
        groq_api_key="unused",
    )
    resolver = EntityResolver(
        aliases={},
        player_full_names={"LeBron James"},
        player_last_names={"james"},
        team_names=set(),
        team_abbreviations=set(),
        default_season="2024-25",
        enable_fuzzy_matching=False,
    )
    engine = QueryEngine(
        resolver=resolver,
        llm_client=SqlThenFailSummary(),
        engine=object(),  # type: ignore[arg-type]
        settings=settings,
    )
    monkeypatch.setattr(
        "app.core.engine.execute_select",
        lambda *args, **kwargs: (["full_name", "avg_points"], [["LeBron James", 25.0]]),
    )
    monkeypatch.setattr(
        "app.core.engine.validate_read_only_sql",
        lambda sql: sql,
    )

    result = engine.run("LeBron James average points in 2024-25")
    assert result.status == "success"
    assert result.summary is None
    assert result.rows


def test_engine_attaches_summary_on_success(monkeypatch):
    from app.config import Settings
    from app.core.engine import QueryEngine
    from app.services.entity_resolver import EntityResolver

    class SqlWithSummary:
        def generate_sql(self, *args, **kwargs) -> str:
            return "SELECT 1"

        def generate_result_summary(self, *args, **kwargs) -> str:
            return "LeBron James averaged 25.0 points in 2024-25."

    settings = Settings(enable_result_summary=True, groq_api_key="unused")
    resolver = EntityResolver(
        aliases={},
        player_full_names={"LeBron James"},
        player_last_names={"james"},
        team_names=set(),
        team_abbreviations=set(),
        default_season="2024-25",
        enable_fuzzy_matching=False,
    )
    engine = QueryEngine(
        resolver=resolver,
        llm_client=SqlWithSummary(),
        engine=object(),  # type: ignore[arg-type]
        settings=settings,
    )
    monkeypatch.setattr(
        "app.core.engine.execute_select",
        lambda *args, **kwargs: (["full_name", "avg_points"], [["LeBron James", 25.0]]),
    )
    monkeypatch.setattr(
        "app.core.engine.validate_read_only_sql",
        lambda sql: sql,
    )

    result = engine.run("LeBron James average points in 2024-25")
    assert result.status == "success"
    assert result.summary == "LeBron James averaged 25.0 points in 2024-25."
