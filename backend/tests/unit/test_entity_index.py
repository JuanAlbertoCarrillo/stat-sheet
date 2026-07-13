from app.services.entity_index import EntityIndex


def make_index() -> EntityIndex:
    return EntityIndex(
        player_names=["Nikola Jokic", "LeBron James", "Joel Embiid"],
        team_names=["Los Angeles Lakers", "Boston Celtics"],
        team_abbreviations=["LAL", "BOS"],
    )


def test_fuzzy_typo_resolves_lebrun_to_lebron():
    index = make_index()
    assert index.best_player_match("LeBrun James") == "LeBron James"


def test_unknown_player_not_matched():
    index = make_index()
    assert index.best_player_match("Zylon McBasketball") is None


def test_search_returns_player_and_team_hits():
    index = make_index()
    hits = index.search("Laker", limit=3)
    assert hits
    assert any(hit.entity_type == "team" for hit in hits)
    assert any("Lakers" in hit.canonical for hit in hits)
