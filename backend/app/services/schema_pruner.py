"""Schema pruning — send only relevant table DDL to the LLM."""

from __future__ import annotations

import re

from app.models.ddl import ALLOWED_TABLES, to_ddl_string
from app.schemas.prompt_context import ResolvedEntities

TEAM_HINT_PATTERN = re.compile(
    r"\b(lakers|celtics|warriors|nuggets|heat|knicks|bulls|nets|suns|"
    r"team|teams|laker|celtic)\b",
    re.I,
)
PLAYER_ENTITY_HINT_PATTERN = re.compile(
    r"\b(player|players|scorer|scorers|compare|vs\.?|versus)\b",
    re.I,
)


def tables_for_query(query: str, entities: ResolvedEntities | None = None) -> frozenset[str]:
    """Select minimal table set needed for the resolved query context."""
    entities = entities or ResolvedEntities()
    needed: set[str] = {"box_scores", "games"}

    if entities.player_names or PLAYER_ENTITY_HINT_PATTERN.search(query):
        needed.add("players")

    if (
        entities.team_name
        or entities.team_abbreviation
        or TEAM_HINT_PATTERN.search(query)
    ):
        needed.add("teams")

    # Team-only aggregates may omit players when no player names are resolved.
    if entities.team_name or entities.team_abbreviation or TEAM_HINT_PATTERN.search(query):
        team_only = not entities.player_names and not PLAYER_ENTITY_HINT_PATTERN.search(query)
        if team_only and "players" in needed:
            needed.discard("players")

    return frozenset(needed & ALLOWED_TABLES)


def pruned_ddl_string(query: str, entities: ResolvedEntities | None = None) -> str:
    return to_ddl_string(tables_for_query(query, entities))
