---
name: self-governance
description: Maintain AgentsKit's own .agents governance tree, generated MCP layer, commit conventions and hooks safely.
---

# Self-Governance

Use this skill when changing AgentsKit's own `.agents/` governance files, generated layer, Git hooks or commit policy.

1. Read `PROTOCOL.md`, `CONSTRAINTS.md`, `.agents/memorys/status.md`, `.agents/memorys/decisions.md` and `.agents/memorys/pitfalls.md` before editing.
2. Edit canonical sources only: `.agents/` (rules/skills/agents/memorys/mcp.json/targets.json), code under `agents_kit/`, `packs/`, `templates/`, scripts, tests and docs.
3. Do not hand-edit generated `.mcp.json`, `.opencode/opencode.json`, rendered host adapter outputs or root AGENTS marker regions: run `PYTHONPATH=. python3 -m agents_kit --repo . sync` (and `check --json`); use `sync --prune` for stale kit-generated host outputs.
4. Rules/skills/memory remain canonical sources; keep `targets.json.packs` and agent skill references consistent with `.agents/` content.
5. For commit policy changes: update `scripts/commit-lint.py`, `tests/test_commit_lint.py`, `.commitlint.json`, `.githooks/*`, English/zh-CN docs, then run `python3 -m unittest discover -s tests` and `./scripts/commit-lint.py` on the new commit message.
6. Never commit secrets or `.agents/mcp.local.json`; never bypass hooks or rewrite published history. Validate with `python3 scripts/check-doc-links.py` and `python3 -m agents_kit --repo . check --json`.
