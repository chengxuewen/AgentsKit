# Status

- Project: **AgentsKit** v0.1.0 (`agents-kit` / Python package `agents_kit`), Python 3.8+ standard-library CLI and governance toolkit.
- Current branch/state: local `main` (no pushed remote history confirmed via `git ls-remote origin`); initial repository commit imported the skeleton, MCP lifecycle, cross-platform launchers and bilingual docs; commit message rewritten to the new convention without changing its tree.
- Implemented:
  - MCP catalog schema 2 (`packs/mcp/servers.json`, 4 built-ins: `local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`).
  - `.agents/mcp.json` schema 2 selection/overrides/custom entries, legacy schema 1 read/migration via `adopt --write`.
  - CLI: global `--repo`/`--kit-bin`/`--lang`/`--version`; `init --mcp`, `adopt`, `sync` (MCP layer), `check` (`mcp` gate), `status`, `doctor`, `mcp list/status/enable/disable`; `upgrade`/`dev install-cache` remain placeholders.
  - Cross-platform: POSIX `.sh` + Windows `.cmd` wrappers over shared Python launcher (`scripts/agents/mcp-launch.py`, `scripts/agents-kit.cmd`, shim cmd template).
  - Commit conventions: `docs/commit-conventions.md` + zh-CN mirror, `scripts/commit-lint.py`, `.commitlint.json`, `.githooks/commit-msg`, `.githooks/pre-commit`, `scripts/install-hooks.sh`, `scripts/check-doc-links.py`, `tests/test_commit_lint.py`.
  - Self-governance tree: `.agents/targets.json`, `.agents/mcp.json`, `.agents/rules/common/*`, `.agents/skills/{self-governance,repo-audit}`, `.agents/agents/{code-reviewer,maintainer}.md`, `.agents/memorys/*`; generated `.mcp.json` + `.opencode/opencode.json` via `sync`; launcher files under `scripts/agents/`; `AGENTS.md` hub with manually maintained `agents-skills`/`agents-memory` markers.
- Tests: `python3 -m unittest discover -s tests` = 56 tests pass (46 prior + 10 commit-lint tests), Python 3.8.19.
- Known placeholders: non-MCP `sync` surfaces (OpenCode instructions/agents, root docs markers, rules/skills/memory rendering), `check` `drift`/`skills`/`rules`/`memory`/`nested` gates, `--staged`/`--worktrees`/`--nested`, `upgrade`, `dev install-cache`, full self-contained wheel/pyz packaging with `packs/`/`templates/`.
- Last verified: MCP `sync`/`check` on this repo, commit-lint on rewritten initial commit and new commits, full unittest (56 pass), and relative Markdown link check (`scripts/check-doc-links.py`).
