from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://statsheet:statsheet@localhost:5432/statsheet"
    groq_api_key: str = ""
    llm_model: str = "llama-3.3-70b-versatile"
    # Fast/cheap model for 1–2 sentence result summaries (override if deprecated).
    summary_llm_model: str = "llama-3.1-8b-instant"
    default_season: str = "2024-25"
    max_query_length: int = 500
    max_completion_tokens: int = 700
    max_summary_tokens: int = 180
    statement_timeout_ms: int = 5000
    max_result_rows: int = 100
    player_aliases_path: Path = PROJECT_ROOT / "data" / "player_aliases.json"
    enable_fuzzy_matching: bool = True
    enable_schema_pruning: bool = True
    enable_result_summary: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
