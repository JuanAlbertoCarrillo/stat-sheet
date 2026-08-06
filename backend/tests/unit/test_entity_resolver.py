from app.services.entity_resolver import EntityResolver
from tests.conftest import make_test_resolver


def test_fuzzy_typo_corrects_lebrun_to_lebron():
    resolver = make_test_resolver()
    result = resolver.resolve("Average points by LeBrun James in 2024-25")
    assert result.status == "ok"
    assert result.fuzzy_corrections.get("LeBrun James") == "LeBron James"
    assert "LeBron James" in (result.normalized_query or "")
    assert "LeBrun" in (result.warning or "")


def test_unknown_player_still_detected_without_fuzzy_match():
    resolver = make_test_resolver()
    result = resolver.resolve("Average points by Zylon McBasketball in 2024-25")
    assert result.status == "unknown_entity"
    assert "Zylon McBasketball" in (result.error or "")


def test_unsupported_playoffs():
    resolver = make_test_resolver()
    result = resolver.resolve("Jokic stats in the 2024 playoffs")
    assert result.status == "unsupported_query"


def test_unsupported_three_pointers():
    resolver = make_test_resolver()
    result = resolver.resolve(
        "top 3 three pointer from boston, chicago and Minnesota on 2024-2025"
    )
    assert result.status == "unsupported_query"
    assert "three-pointer" in (result.error or "").lower()


def test_top_three_scorers_not_flagged_as_three_pointers():
    resolver = make_test_resolver()
    result = resolver.resolve("Top three Lakers scorers in 2024-25")
    assert result.status == "ok"


def test_long_season_format_normalized():
    resolver = make_test_resolver()
    result = resolver.resolve("Top 3 Lakers scorers in 2024-2025")
    assert result.status == "ok"
    assert result.resolved_entities.season == "2024-25"


def test_default_season_warning():
    resolver = make_test_resolver()
    result = resolver.resolve("Top 5 Lakers scorers")
    assert result.status == "ok"
    assert result.warning is not None
    assert "2024-25" in result.warning
    assert result.engine_assumptions.season == "2024-25"
    assert result.resolved_entities.result_limit == 5
    assert result.resolved_entities.team_name == "Los Angeles Lakers"


def test_explicit_season_in_resolved_entities():
    resolver = make_test_resolver()
    result = resolver.resolve("Nikola Jokic assists in 2023-24")
    assert result.status == "ok"
    assert result.resolved_entities.season == "2023-24"
    assert result.engine_assumptions.season is None


def test_season_ending_sets_resolved_season():
    resolver = make_test_resolver()
    result = resolver.resolve("Who scored the most points in the 2024 season?")
    assert result.status == "ok"
    assert result.resolved_entities.season == "2023-24"
    assert "2023-24" in (result.warning or "")


def test_alias_resolution_ok():
    resolver = make_test_resolver()
    result = resolver.resolve("LBJ points per game in 2024-25")
    assert result.status == "ok"
    assert result.resolved_aliases.get("LBJ") == "LeBron James"
    assert "LeBron James" in (result.normalized_query or "")


def test_compare_query_does_not_flag_verb():
    resolver = make_test_resolver()
    result = resolver.resolve("Compare Embiid vs Giannis rebounds in 2023-24")
    assert result.status == "ok"


def test_nickname_alias_followed_by_surname_not_duplicated():
    resolver = EntityResolver(
        aliases={"Steph": "Stephen Curry"},
        player_full_names={"Stephen Curry", "Nikola Jokic"},
        player_last_names={"curry", "jokic"},
        team_names=set(),
        team_abbreviations=set(),
        default_season="2024-25",
    )
    result = resolver.resolve("Jokic vs Steph Curry assists per game in 2022-23")
    assert result.status == "ok"
    assert "Stephen Curry Curry" not in (result.normalized_query or "")
    assert "Stephen Curry" in (result.normalized_query or "")
