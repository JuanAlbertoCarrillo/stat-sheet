"""Lightweight entity search index (character n-grams + difflib).

Provides vector-style similarity search over player and team names without
external embedding models. Used for fuzzy typo correction and entity retrieval.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from difflib import SequenceMatcher


def _char_ngrams(text: str, n: int = 3) -> dict[str, float]:
    normalized = re.sub(r"[^a-z0-9']+", " ", text.lower()).strip()
    if len(normalized) < n:
        return {normalized: 1.0} if normalized else {}
    counts: dict[str, int] = {}
    for i in range(len(normalized) - n + 1):
        gram = normalized[i : i + n]
        counts[gram] = counts.get(gram, 0) + 1
    total = float(sum(counts.values()))
    return {gram: count / total for gram, count in counts.items()}


def _cosine_similarity(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a.get(k, 0.0) * b.get(k, 0.0) for k in set(a) | set(b))
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


@dataclass(frozen=True)
class EntityHit:
    entity_type: str  # "player" | "team"
    canonical: str
    score: float


class EntityIndex:
    """In-memory n-gram index for players and teams."""

    def __init__(
        self,
        *,
        player_names: list[str],
        team_names: list[str],
        team_abbreviations: list[str],
    ) -> None:
        self._entries: list[tuple[str, str, dict[str, float]]] = []
        for name in player_names:
            self._entries.append(("player", name, _char_ngrams(name)))
        for name in team_names:
            self._entries.append(("team", name, _char_ngrams(name)))
        for abbr in team_abbreviations:
            self._entries.append(("team", abbr.upper(), _char_ngrams(abbr)))

    def search(self, query: str, *, limit: int = 5, min_score: float = 0.35) -> list[EntityHit]:
        query_vec = _char_ngrams(query)
        hits: list[EntityHit] = []
        for entity_type, canonical, vec in self._entries:
            score = _cosine_similarity(query_vec, vec)
            if score >= min_score:
                hits.append(EntityHit(entity_type=entity_type, canonical=canonical, score=score))
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits[:limit]

    def best_player_match(
        self,
        candidate: str,
        *,
        min_vector_score: float = 0.45,
        min_sequence_ratio: float = 0.82,
    ) -> str | None:
        """Resolve a typo'd player name to the closest canonical full name."""
        candidate_lower = candidate.lower()
        best_name: str | None = None
        best_score = 0.0

        for entity_type, canonical, vec in self._entries:
            if entity_type != "player":
                continue
            vector_score = _cosine_similarity(_char_ngrams(candidate), vec)
            sequence_score = SequenceMatcher(None, candidate_lower, canonical.lower()).ratio()
            combined = (vector_score * 0.4) + (sequence_score * 0.6)
            if combined > best_score:
                best_score = combined
                best_name = canonical

        if best_name is None:
            return None

        # Require both signals to exceed reasonable floors for typos like LeBrun -> LeBron.
        top_vector = max(
            (
                _cosine_similarity(_char_ngrams(candidate), vec)
                for et, _, vec in self._entries
                if et == "player"
            ),
            default=0.0,
        )
        top_sequence = SequenceMatcher(None, candidate_lower, best_name.lower()).ratio()
        if top_vector >= min_vector_score and top_sequence >= min_sequence_ratio:
            return best_name
        if top_sequence >= 0.90:
            return best_name
        return None
