from __future__ import annotations

from dataclasses import dataclass, field

MVP_SEASONS = ("2022-23", "2023-24", "2024-25")
SUPPORTED_BOX_SCORE_STATS = (
    "points",
    "assists",
    "rebounds",
    "steals",
    "blocks",
    "turnovers",
    "minutes_played",
)


@dataclass
class ResolvedEntities:
    player_names: list[str] = field(default_factory=list)
    team_abbreviation: str | None = None
    team_name: str | None = None
    season: str | None = None
    calendar_year: int | None = None
    result_limit: int | None = None

    def to_prompt_block(self) -> str:
        lines = ["Resolved entities:"]
        if self.player_names:
            for name in self.player_names:
                lines.append(f"- player_name: {name}")
        else:
            lines.append("- player_name: null")
        if self.team_abbreviation:
            lines.append(
                f"- team_abbreviation: {self.team_abbreviation} "
                "(SQL: teams.abbreviation — never teams.team_abbreviation)"
            )
        else:
            lines.append("- team_abbreviation: null")
        lines.append(f"- team_name: {self.team_name or 'null'} (SQL: teams.team_name)")
        lines.append(f"- season: {self.season or 'null'}")
        lines.append(f"- calendar_year: {self.calendar_year or 'null'}")
        lines.append(f"- result_limit: {self.result_limit or 'null'}")
        return "\n".join(lines)


@dataclass
class EngineAssumptions:
    regular_season_only: bool = True
    minimum_minutes_rule: str = "greater_than_0"
    maximum_rows: int = 100
    season: str | None = None
    supported_seasons: tuple[str, ...] = MVP_SEASONS

    def to_prompt_block(self) -> str:
        lines = [
            "Engine assumptions:",
            f"- regular_season_only: {str(self.regular_season_only).lower()}",
            f"- minimum_minutes: {self.minimum_minutes_rule}",
            f"- maximum_rows: {self.maximum_rows}",
            f"- supported_seasons: {', '.join(self.supported_seasons)}",
        ]
        if self.season:
            lines.append(f"- season: {self.season}")
        return "\n".join(lines)
