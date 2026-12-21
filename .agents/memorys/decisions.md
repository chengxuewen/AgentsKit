# Decisions

Accepted architecture decisions live in `docs/adr/` (and mirrors in `docs/zh-CN/adr/`). Summary:

- **ADR-0001 — Narrow scope**: do not build the full AgentOutrigger control plane; converge existing `.agents/` toolchains into AgentsKit CLI (rendering/scaffolding/validation first; no memory storage, locks or leases).
- **ADR-0002 — Python 3.8+ stdlib CLI**: no Rust rewrite, no third-party runtime deps, no TUI/WebUI; offline-capable.
- **ADR-0003 — `.agents/` single source of truth**: keep existing layout (`.agents/`, root docs markers, `.mcp.json`, `.opencode/*`); no `.outrigger/` or parallel config tree.
- **ADR-0004 — Distribution + dev override**: immutable release artifacts in future, explicit dev overrides (`AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`), `AGENTS_KIT_FORBID_DEV=1` in CI, dev never writes `kit.lock`, generated files omit version.
- **ADR-0005 — Localization**: English default, `zh-CN` supported via `--lang`/`AGENTS_KIT_LANG` and mirrored docs; JSON keys English.
- **ADR-0006 — Commit conventions and self-governance**: adopt Conventional Commits/Angular/gitlint-inspired format enforced by stdlib `scripts/commit-lint.py` + `.githooks`; require truthful body/validation, atomic commits, no mandatory AI trailer; dogfood `.agents/` for this repo (targets/MCP/rules/skills/roles/memory) while non-MCP rendering stays explicitly manual until implemented.
- **MCP catalog**: schema 2 with 4 built-ins (`local-codegraph` 1.6.7 enabled, `local-playwright` 0.0.82 disabled, `local-serena` 2.1.0 enabled, `local-mcap` project provider disabled); project selection schema 2 with explicit 4 entries, legacy schema 1 migration, runtime-only `.agents/mcp.local.json`.
- **Cross-platform launcher**: shared Python core (`scripts/agents/mcp-launch.py`) with POSIX `.sh` and Windows `.cmd` wrappers; Windows renders `cmd /c ...mcp-launch.cmd <name>` and project shim has `.cmd` variant.
- **Commit history rewrite**: unpublished initial commit message rewritten to convention with tree hash verified unchanged; published history is never rewritten.
