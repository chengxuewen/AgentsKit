---
name: self-governance
description: "Use when maintaining a repository's own .agents governance tree, generated layer, MCP selection, commit policy, hooks, docs or preset packs. Preserves .agents as the single source of truth and verifies changes with project gates."
---

# Self-Governance

Maintain the agent governance system safely in this repository or an AgentsKit-managed project.

1. Read the authoritative protocol/constraints (`PROTOCOL.md`, `CONSTRAINTS.md`, `.agents/memorys/status.md`, `decisions.md`, `pitfalls.md`) before editing.
2. Edit canonical sources only: `.agents/` (rules/skills/agents/teams/memorys/mcp.json/targets.json), kit `packs/`/`templates/` when working on AgentsKit itself, code, scripts, tests and docs.
3. Do not hand-edit generated files (`.mcp.json`, `.opencode/opencode.json`, launcher outputs, rendered host adapters, root AGENTS marker regions): edit `.agents/` and run the project's sync/check commands; use `sync --prune` for stale kit-generated host outputs.
4. Keep canonical sources consistent: `targets.json.packs` and agent skill references must match actual `.agents/` files; root AGENTS marker regions are generated/drift-checked where supported. Never bypass `check`/tests.
5. For protocol/CLI changes: update protocol + ADR first, then implementation, tests, English docs and zh-CN mirrors; add CLI strings in both locales.
6. For hook/commit-policy changes: update the linter, tests, config, hooks and docs; run all tests, link checks and project `check --json`.
7. Never commit secrets or local MCP overrides; never bypass hooks or rewrite published history. Record decisions/lessons in memory.

Verification checklist: unit tests, documentation links, `status`/`check --json`, and diff review of generated files.
