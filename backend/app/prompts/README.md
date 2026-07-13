# LLM prompts

Edit `sql_generation_system.md` to tune SQL generation behavior.

## Placeholders

| Placeholder | Filled by |
|-------------|-----------|
| `{schema_ddl}` | Live schema from `app.models.ddl.to_ddl_string()` |
| `{resolved_entities}` | Structured filters from `entity_resolver` (players, teams, season, limits) |
| `{engine_assumptions}` | Mandatory defaults (regular season, minutes rule, row cap, assumed season) |

User-facing warnings are **not** injected into the prompt. The resolver builds assumptions separately from UI warning text.

Changes take effect on the next query (the file is read at runtime).
