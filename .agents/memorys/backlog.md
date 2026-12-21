# Backlog

Priority candidates after v0.1.0 self-governance setup:

1. **Non-MCP sync surfaces**: implement deterministic rendering for `AGENTS.md` marker regions (`agents-skills`, `agents-memory`), rules/skills/memory indexes or `CONSTRAINTS.md` references, and OpenCode instructions/agents; add drift checks/tests. Until then these files are manually maintained and documented as such.
2. **Remaining gates**: `drift`, `skills` (frontmatter/trigger/registry), `rules` (references/forbidden paths), `memory` (numbering/ownership/quota), `nested` (read-only report); implement `check --staged`/`--worktrees`/`--nested` and `sync --worktrees`.
3. **Release/distribution**: self-contained wheel/pyz bundling `packs/` and `templates/`, `upgrade --to`, `.agents/kit.lock` writing/3-way merge, `dev install-cache`, Gitee release automation; keep dev/CI forbid-dev guarantees.
4. **MCP lifecycle refinements**: richer dependency probes (Playwright browser detection portability), MCP launch smoke tests, optional schema/launcher validation, clearer Windows `.cmd` wrapper tests if a Windows runner is available.
5. **CI integration**: add Gitee/GitHub workflow example running `python3 -m unittest discover -s tests`, `python3 -m agents_kit --repo . check --json`, `python3 scripts/commit-lint.py` on PR/commit messages and doc link checks; document signed/merge policies if needed.
6. **Governance evolution**: when non-MCP sync lands, move `.agents/rules`/skills/memory into generated AGENTS markers and add gate checks for self-governance consistency; keep ADR/CHANGELOG/docs mirrors updated.
7. **Upgrade/optional adapter work**: codebuddy/qoder adapters, install/upgrade conflict reporting, selective pack installs (do not expand into AgentOutrigger/control-plane scope).
