# Constraints (AgentsKit)

Project-specific rules for AgentsKit itself. They extend, and must stay consistent with, [CONSTRAINTS.md](../../../CONSTRAINTS.md).

1. Verify immediately after every change; on failure stop, re-read and restore before attempting another fix.
2. Never weaken, bypass or delete a gate/test/hook to make a change pass; fix the source or validator instead.
3. `.agents/` is the single source of truth for this repository's agent governance. Do not add `.outrigger/` or a parallel config tree.
4. Never hand-edit generated files (`.mcp.json`, `.opencode/opencode.json`, launcher outputs). Edit `.agents/`, templates or code and run `agents-kit sync`.
5. Do not commit, push or publish releases unless the owner explicitly asks. Never use `git commit --no-verify` to bypass hooks.
6. Follow [docs/commit-conventions.md](../../../docs/commit-conventions.md) and [scripts/commit-lint.py](../../../scripts/commit-lint.py) for every commit, including AI-generated commits.
7. Keep Python 3.8+ compatibility and standard-library-only runtime. No TUI/WebUI, SQLite, daemon, MCP gateway, LSP bridge or memory storage engine.
8. Generated files must be deterministic/idempotent and must not embed the kit version. Never render `.agents/mcp.local.json` or secrets into tracked files.
9. Default documentation/UI language is English; update English primary and `zh-CN` mirrors together, and add CLI strings to `agents_kit/i18n.py` in both locales.
10. Dev overrides (`AGENTS_KIT_DEV`, `AGENTS_KIT_BIN`, `--kit-bin`) must be refused when `AGENTS_KIT_FORBID_DEV=1`; dev mode never writes `.agents/kit.lock`.
11. Every conclusion/report must carry evidence (command output or file:line); mark unverified inference as speculation.
12. Non-MCP sync surfaces (rules/skills/memory/AGENTS markers) are manually maintained in v0.1.0; do not claim they are generated until implemented and tested.
