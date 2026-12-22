# Memory Templates

Templates for the canonical Markdown memory files under `.agents/memorys/`. AgentsKit embeds no storage engine, database, lock service or background daemon; optional external memory MCP backends (Basic Memory/ReMe) or the offline `sqlite-fts5` sidecar are selected via `targets.json.memory` (ADR-0027).

| File | Purpose |
|---|---|
| [status.md](status.md) | Current phase, implemented state, known placeholders and next steps |
| [conventions.md](conventions.md) | Durable project conventions, preferences and verification commands |
| [decisions.md](decisions.md) | Architecture/process decisions and trade-offs (ADR summary or project decision log) |
| [pitfalls.md](pitfalls.md) | Discovered failures with root cause, fix and prevention |
| [backlog.md](backlog.md) | Prioritized follow-up work with acceptance criteria and unlock conditions |

Rules:
- Keep entries concise, dated and evidence-linked; update existing entries instead of duplicating.
- Memory is committed alongside code as auditable project history; never store secrets or local machine paths.
- Use stable IDs (`PIT-001`, `ADR-001`, `P1-...`) and keep cross-references consistent.
- Record decisions that affect contracts/architecture; put executable prevention in `.agents/rules/` or tests.
