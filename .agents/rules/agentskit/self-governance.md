# Self-Governance (AgentsKit)

Project-specific workflow when changing AgentsKit's own `.agents/` governance tree, generated layer, Git hooks or commit policy. The reusable generic procedure lives in [`.agents/skills/self-governance/SKILL.md`](../../skills/self-governance/SKILL.md).

1. Read [PROTOCOL.md](../../../PROTOCOL.md), [CONSTRAINTS.md](../../../CONSTRAINTS.md), [status.md](../../memorys/status.md), [decisions.md](../../memorys/decisions.md) and [pitfalls.md](../../memorys/pitfalls.md) before editing.
2. Edit canonical sources only: `.agents/` (rules/skills/agents/memorys/mcp.json/targets.json), code under `agents_kit/`, `packs/`, `templates/`, scripts, tests and docs.
3. Do not hand-edit generated `.mcp.json`, `.opencode/opencode.json`, rendered host adapter outputs or root AGENTS marker regions: run `PYTHONPATH=. python3 -m agents_kit --repo . sync` (and `check --json`); use `sync --prune` for stale kit-generated host outputs.
4. `.agents/` is the single authoring source for project rules (`.agents/rules/agentskit/`) and all built-in rule/skill/agent/team content (17 rule packs, 56 skills = 8 workflow entries + 48 specialist skills, 27 roles, 10 teams); `packs/` holds only catalog/profiles/templates/metadata and release builds assemble the logical embedded `packs/` tree from `.agents/` (ADR-0029). Edit preset content once under `.agents/`; refresh ledger/metadata with `packs install --declared`.
5. For commit policy changes: update [scripts/commit-lint.py](../../../scripts/commit-lint.py), `tests/test_commit_lint.py`, `.commitlint.json`, `.githooks/*`, English/zh-CN docs, then run `python3 -m unittest discover -s tests` and `./scripts/commit-lint.py` on the new commit message.
6. Never commit secrets or `.agents/mcp.local.json`; never bypass hooks or rewrite published history. Validate with `python3 scripts/check-doc-links.py` and `python3 -m agents_kit --repo . check --json`.
