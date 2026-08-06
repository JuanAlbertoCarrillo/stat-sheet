from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.config import Settings, get_settings
from app.schemas.prompt_context import EngineAssumptions, ResolvedEntities
from app.services.entity_index import EntityIndex

SUPPORTED_STATS = frozenset(
    {
        "points",
        "assists",
        "rebounds",
        "steals",
        "blocks",
        "turnovers",
        "minutes",
        "games",
        "scoring",
        "score",
        "stats",
    }
)

UNSUPPORTED_PATTERNS = [
    (re.compile(r"\bplayoffs?\b", re.I), "playoffs"),
    (re.compile(r"\bpreseason\b|\bpre-season\b", re.I), "preseason"),
    (re.compile(r"\ball-star\b", re.I), "all-star games"),
    (re.compile(r"\btrue shooting\b|\bts%|\btss\b", re.I), "true shooting percentage"),
    (re.compile(r"\busage rate\b|\busg%|\busage%\b", re.I), "usage percentage"),
    (re.compile(r"\boffensive rating\b|\boffrating\b|\boff rating\b", re.I), "offensive rating"),
    (
        re.compile(
            r"\bthree[-\s]?pointers?\b|\b3[-\s]?pointers?\b|\b3\s*p(?:t|m)s?\b|"
            r"\bfg3m?\b|\bthree[-\s]?point(?:ers?)?\b",
            re.I,
        ),
        "three-pointers",
    ),
    (re.compile(r"\bnfl\b|\bmlb\b|\bnhl\b|\bpremier league\b", re.I), "non-NBA sport"),
]

from app.schemas.prompt_context import MVP_SEASONS
SEASON_PATTERN = re.compile(r"\b20\d{2}-(?:\d{2})\b")
# Accept "2024-2025" and normalize to NBA short form "2024-25".
LONG_SEASON_PATTERN = re.compile(r"\b(20\d{2})-(20\d{2})\b")
CALENDAR_YEAR_PATTERN = re.compile(r"\bin 20\d{2}\b", re.I)
SEASON_ENDING_PATTERN = re.compile(r"\b20(\d{2})\s+season\b", re.I)
TOP_N_PATTERN = re.compile(r"\btop\s+(\d+)\b", re.I)
REPEATED_WORD_PATTERN = re.compile(r"\b(\w+)(\s+\1\b)+", re.I)
NAME_CANDIDATE_PATTERN = re.compile(
    r"\b([A-Z][A-Za-z]+(?:'[A-Za-z]+)?(?:\s+[A-Z][A-Za-z]+(?:'[A-Za-z]+)?)+)\b"
)
NAME_STOPWORDS = frozenset(
    {
        "compare",
        "total",
        "average",
        "top",
        "who",
        "what",
        "which",
        "show",
        "list",
        "how",
        "many",
        "most",
        "least",
        "best",
        "worst",
        "give",
        "find",
        "get",
    }
)


@dataclass
class ResolutionResult:
    status: str = "ok"
    error: str | None = None
    warning: str | None = None
    resolved_aliases: dict[str, str] = field(default_factory=dict)
    normalized_query: str | None = None
    assumed_season: str | None = None
    resolved_entities: ResolvedEntities = field(default_factory=ResolvedEntities)
    engine_assumptions: EngineAssumptions = field(default_factory=EngineAssumptions)
    fuzzy_corrections: dict[str, str] = field(default_factory=dict)


class EntityResolver:
    def __init__(
        self,
        *,
        aliases: dict[str, str],
        player_full_names: set[str],
        player_last_names: set[str],
        team_names: set[str],
        team_abbreviations: set[str],
        default_season: str,
        max_result_rows: int = 100,
        enable_fuzzy_matching: bool = True,
        entity_index: EntityIndex | None = None,
    ) -> None:
        self.aliases = aliases
        self.player_full_names = {name.lower() for name in player_full_names}
        self.player_full_names_original = sorted(player_full_names, key=len, reverse=True)
        self.player_last_names = {name.lower() for name in player_last_names}
        self.team_names = {name.lower() for name in team_names}
        self.team_names_original = sorted(team_names, key=len, reverse=True)
        self.team_abbreviations = {abbr.lower() for abbr in team_abbreviations}
        self.team_abbreviations_original = sorted(team_abbreviations, key=len, reverse=True)
        self.default_season = default_season
        self.max_result_rows = max_result_rows
        self.enable_fuzzy_matching = enable_fuzzy_matching
        self._entity_index = entity_index or EntityIndex(
            player_names=self.player_full_names_original,
            team_names=self.team_names_original,
            team_abbreviations=self.team_abbreviations_original,
        )
        self._alias_pattern = re.compile(
            r"\b(" + "|".join(re.escape(k) for k in sorted(aliases, key=len, reverse=True)) + r")\b"
        ) if aliases else None

    @classmethod
    def from_database(cls, engine: Engine, settings: Settings | None = None) -> "EntityResolver":
        settings = settings or get_settings()
        aliases = json.loads(settings.player_aliases_path.read_text(encoding="utf-8"))

        with engine.connect() as conn:
            players = conn.execute(
                text("SELECT full_name, last_name FROM players")
            ).fetchall()
            teams = conn.execute(
                text("SELECT team_name, abbreviation FROM teams")
            ).fetchall()

        return cls(
            aliases=aliases,
            player_full_names={row[0] for row in players},
            player_last_names={row[1] for row in players},
            team_names={row[0] for row in teams},
            team_abbreviations={row[1] for row in teams},
            default_season=settings.default_season,
            max_result_rows=settings.max_result_rows,
            enable_fuzzy_matching=settings.enable_fuzzy_matching,
        )

    def resolve(self, query: str) -> ResolutionResult:
        if not query.strip():
            return ResolutionResult(status="invalid_request", error="Query cannot be empty")
        if len(query) > 500:
            return ResolutionResult(status="invalid_request", error="Query exceeds 500 character limit")
        if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in query):
            return ResolutionResult(status="invalid_request", error="Query contains invalid control characters")

        for pattern, label in UNSUPPORTED_PATTERNS:
            if pattern.search(query):
                return ResolutionResult(
                    status="unsupported_query",
                    error=f"Unsupported request: {label} is out of scope for MVP",
                )

        result = ResolutionResult()
        normalized = query

        if self._alias_pattern:
            resolved_aliases: dict[str, str] = {}

            def replace_alias(match: re.Match[str]) -> str:
                alias = match.group(1)
                canonical = self.aliases[alias]
                resolved_aliases[alias] = canonical
                return canonical

            normalized = self._alias_pattern.sub(replace_alias, query)
            # A nickname alias followed by the surname (e.g. "Steph Curry" ->
            # "Stephen Curry Curry") leaves a duplicated word; collapse it.
            normalized = REPEATED_WORD_PATTERN.sub(r"\1", normalized)
            result.resolved_aliases = resolved_aliases

        result.normalized_query = normalized

        unknown = self._find_unknown_player(normalized)
        if unknown:
            corrected = self._try_fuzzy_player_correction(unknown)
            if corrected:
                normalized = re.sub(
                    re.escape(unknown),
                    corrected,
                    normalized,
                    count=1,
                    flags=re.I,
                )
                result.fuzzy_corrections[unknown] = corrected
                result.normalized_query = normalized
                fuzzy_msg = f"Interpreted '{unknown}' as {corrected}."
                result.warning = (
                    f"{result.warning} {fuzzy_msg}".strip()
                    if result.warning
                    else fuzzy_msg
                )
            else:
                return ResolutionResult(
                    status="unknown_entity",
                    error=f"Could not resolve player: '{unknown}'",
                )

        season_warning = self._season_warning(query)
        if season_warning:
            result.warning = season_warning["message"]
            result.assumed_season = season_warning["season"]

        result.resolved_entities, result.engine_assumptions = self._build_prompt_context(
            query=query,
            normalized=normalized,
            resolved_aliases=result.resolved_aliases,
            assumed_season=result.assumed_season,
        )

        if not result.warning and result.engine_assumptions.season:
            result.warning = f"Assumed season {result.engine_assumptions.season} (most recent)."

        return result

    def _build_prompt_context(
        self,
        *,
        query: str,
        normalized: str,
        resolved_aliases: dict[str, str],
        assumed_season: str | None,
    ) -> tuple[ResolvedEntities, EngineAssumptions]:
        entities = ResolvedEntities()
        assumptions = EngineAssumptions(maximum_rows=self.max_result_rows)

        player_names = list(dict.fromkeys(resolved_aliases.values()))
        query_lower = normalized.lower()
        for name in self.player_full_names_original:
            if name.lower() in query_lower and name not in player_names:
                player_names.append(name)
        entities.player_names = player_names

        for abbr in self.team_abbreviations_original:
            if re.search(rf"\b{re.escape(abbr)}\b", query, re.I):
                entities.team_abbreviation = abbr.upper()
                break

        if entities.team_abbreviation is None:
            for team_name in self.team_names_original:
                if team_name.lower() in query_lower:
                    entities.team_name = team_name
                    break
                nickname = team_name.split()[-1]
                if re.search(rf"\b{re.escape(nickname)}\b", query, re.I):
                    entities.team_name = team_name
                    break

        top_n = TOP_N_PATTERN.search(query)
        if top_n:
            entities.result_limit = int(top_n.group(1))

        explicit_season = self._extract_season(query)
        if explicit_season:
            entities.season = explicit_season
        elif assumed_season:
            entities.season = assumed_season
        elif not CALENDAR_YEAR_PATTERN.search(query):
            assumptions.season = self.default_season

        calendar_year = CALENDAR_YEAR_PATTERN.search(query)
        if calendar_year and not explicit_season and not assumed_season:
            entities.calendar_year = int(calendar_year.group(0).split()[-1])

        return entities, assumptions

    @staticmethod
    def _extract_season(query: str) -> str | None:
        short = SEASON_PATTERN.search(query)
        if short:
            return short.group(0)
        long = LONG_SEASON_PATTERN.search(query)
        if not long:
            return None
        start_year = int(long.group(1))
        end_year = int(long.group(2))
        if end_year != start_year + 1:
            return None
        return f"{start_year}-{str(end_year)[-2:]}"

    def _find_unknown_player(self, query: str) -> str | None:
        known_full = self.player_full_names | {v.lower() for v in self.aliases.values()}

        for match in NAME_CANDIDATE_PATTERN.finditer(query):
            candidate = self._trim_name_candidate(match.group(1))
            if not candidate:
                continue
            if candidate.lower() in known_full:
                continue
            if candidate.lower() in self.team_names:
                continue
            return candidate

        return None

    @staticmethod
    def _trim_name_candidate(candidate: str) -> str | None:
        parts = candidate.split()
        if parts and parts[0].lower() in NAME_STOPWORDS:
            parts = parts[1:]
        if len(parts) < 2:
            return None
        return " ".join(parts)

    def _try_fuzzy_player_correction(self, candidate: str) -> str | None:
        if not self.enable_fuzzy_matching:
            return None
        return self._entity_index.best_player_match(candidate)

    def _season_warning(self, query: str) -> dict[str, str] | None:
        ending = SEASON_ENDING_PATTERN.search(query)
        if not ending:
            return None
        year = int(ending.group(1))
        if year < 10:
            return None
        season = f"20{year - 1}-{year:02d}"
        if season not in MVP_SEASONS:
            return None
        return {
            "season": season,
            "message": f"Interpreted '20{year} season' as NBA season {season}.",
        }
