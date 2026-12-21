# AgentsKit — Agent Hub and Working Guide

English | [简体中文](AGENTS.zh-CN.md)

This repository is **AgentsKit** itself: a Python 3.8+ stdlib CLI that renders and validates `.agents/` governance configs for consumer repositories. This file is the agent entry hub; the canonical governance source is [`.agents/`](.agents/targets.json).

## Read First

- [PROTOCOL.md](PROTOCOL.md): protocol and data contracts (authoritative)
- [CONSTRAINTS.md](CONSTRAINTS.md): hard constraints (mirrors [.agents/rules/common/constraints.md](.agents/rules/common/constraints.md))
- [docs/commit-conventions.md](docs/commit-conventions.md): mandatory commit message rules and research sources
- [docs/04-architecture.md](docs/04-architecture.md): module boundaries
- [docs/06-dev-workflow.md](docs/06-dev-workflow.md): development, installed-version override, release
- [.agents/rules/common/](.agents/rules/common/commit-message.md): project rules (constraints, security, coding style, commit messages)
- [.agents/memorys/status.md](.agents/memorys/status.md): current state and known placeholders
- [packs/README.md](packs/README.md) and [docs/09-preset-landscape.md](docs/09-preset-landscape.md): built-in preset catalog and research

## Agent Governance Navigation

- **Rules**: [constraints.md](.agents/rules/common/constraints.md), [security.md](.agents/rules/common/security.md), [coding-style.md](.agents/rules/common/coding-style.md), [commit-message.md](.agents/rules/common/commit-message.md)
- **Skills**: [self-governance](.agents/skills/self-governance/SKILL.md), [repo-audit](.agents/skills/repo-audit/SKILL.md), [doc-audit](.agents/skills/doc-audit/SKILL.md), [adjudication-walkthrough](.agents/skills/adjudication-walkthrough/SKILL.md)
- **Roles**: [code-reviewer.md](.agents/agents/code-reviewer.md) (`read_only: true`), [maintainer.md](.agents/agents/maintainer.md)
- **Memory**: [status.md](.agents/memorys/status.md), [conventions.md](.agents/memorys/conventions.md), [decisions.md](.agents/memorys/decisions.md), [pitfalls.md](.agents/memorys/pitfalls.md), [backlog.md](.agents/memorys/backlog.md)
- **Config**: [.agents/targets.json](.agents/targets.json) (schema 3), [.agents/mcp.json](.agents/mcp.json) (schema 2)
- **Generated MCP layer**: [`.mcp.json`](.mcp.json), [`.opencode/opencode.json`](.opencode/opencode.json), launcher files `scripts/agents/mcp-launch.{py,sh,cmd}`
- **Built-in presets**: [`packs/`](packs/README.md) — 22 common rules + 16 language/domain rule packs (105 rule files), 45 skills, 26 expert roles with output/stop contracts, 10 declarative teams with stop/handoff metadata, 5 memory templates, [`index.json`](packs/index.json), 5 reference-closed profiles, optional namespace policy, and [`EVALUATION.md`](packs/EVALUATION.md); attribution in [packs/NOTICE.md](packs/NOTICE.md), decisions in [ADR-0017](docs/adr/0017-built-in-preset-library.md), [ADR-0018](docs/adr/0018-preset-expansion-phase-two.md) and [ADR-0019](docs/adr/0019-packs-install-and-multihost-adapters.md). Install with `agents-kit packs install <profile|pack-id...>`.
- **Local-only**: `.agents/mcp.local.json` is runtime-only, ignored by git, and must never be committed or rendered.

<!-- BEGIN:agents-skills -->
### Skills Index

| Skill | Purpose |
|---|---|
| [`adjudication-walkthrough`](.agents/skills/adjudication-walkthrough/SKILL.md) | Use when multiple design, governance or process choices need explicit owner adjudication one decision at a time before implementation. Walks each decision with evidence, options, trade-offs, recommendation and a recorded ruling, separating owner-only approvals from delegated defaults. |
| [`doc-audit`](.agents/skills/doc-audit/SKILL.md) | Use when asked to audit documentation, decisions or project memory for consistency, stale claims, gaps or phase accuracy, or before a major phase transition. Produces evidence-backed findings across decisions, architecture docs, contracts and agent governance files. |
| [`memory-curation`](.agents/skills/memory-curation/SKILL.md) | Use when writing, promoting, consolidating or querying project memory across cold Markdown storage and an optional hot cache or external memory backend. Preserves cold Markdown as the single source of truth, requires evidence-backed proposals, prevents secret or unverified memory promotion and keeps caches disposable. |
| [`repo-audit`](.agents/skills/repo-audit/SKILL.md) | Use for a read-only whole-repository audit of structure, tests, configs, generated layers, documentation and agent governance. Produces concise evidence-backed findings with severity and impact. |
| [`self-governance`](.agents/skills/self-governance/SKILL.md) | Maintain AgentsKit's own .agents governance tree, generated MCP layer, commit conventions and hooks safely. |
<!-- END:agents-skills -->

<!-- BEGIN:agents-memory -->
### Memory Digest

- **Status** ([status.md](.agents/memorys/status.md)): Project: **AgentsKit** v0.1.0 (`agents-kit` / Python package `agents_kit`), Python 3.8+ standard-library CLI and governance toolkit. / Current branch/state: local `main` (no pushed remote history confirmed via `git ls-remote origin`); initial repository commit imported the skeleton, MCP lifecycle, cross-platform launchers and bilingual docs; commit message rewritten to the new convention without changing its tree. / Implemented:
- **Conventions** ([conventions.md](.agents/memorys/conventions.md)): **Language**: English is the default for docs/UI; maintain `zh-CN` mirrors (`*.zh-CN.md`, `docs/zh-CN/`) with language switchers and valid relative links. JSON keys/identifiers stay stable English. Add CLI strings to `agents_kit/i18n.py` in both `en` and `zh-CN`. / **Runtime**: Python 3.8+ only, standard library only; no third-party runtime dependencies; Python 3.8 syntax rules (no `match`, no runtime `X | Y` unions, no runtime `list[str]` annotations). / **Scope boundaries**: no TUI/WebUI, SQLite/daemon/MCP gateway/LSP bridge/memory storage engine in `agents_kit` or full AgentOutrigger con...
- **Decisions** ([decisions.md](.agents/memorys/decisions.md)): Accepted architecture decisions live in `docs/adr/` (and mirrors in `docs/zh-CN/adr/`). Summary: / **ADR-0001 — Narrow scope**: do not build the full AgentOutrigger control plane; converge existing `.agents/` toolchains into AgentsKit CLI (rendering/scaffolding/validation first; no memory storage, locks or leases). / **ADR-0002 — Python 3.8+ stdlib CLI**: no Rust rewrite, no third-party runtime deps, no TUI/WebUI; offline-capable.
- **Pitfalls** ([pitfalls.md](.agents/memorys/pitfalls.md)): **Partial writes**: `apply_plan` must pre-validate every target before the first write. Earlier per-item validation could write `.mcp.json` before failing on a later symlinked/forbidden target; keep prevalidation and add tests when touching `plan.py`. / **Generated launcher is platform-specific**: `.mcp.json`/opencode use `.sh` on POSIX and `cmd /c ...mcp-launch.cmd` on Windows. Switching OS on a shared checkout causes `MCP_DRIFT`/`MCP_LAUNCHER_MISSING` until `sync` is rerun on that OS; init writes all three launcher files (`py`/`sh`/`cmd`). / **MCP enable/disable only edits `.agents/mcp.js...
- **Backlog** ([backlog.md](.agents/memorys/backlog.md)): Priority candidates after v0.1.0 self-governance setup: / 0. **OpenCode MCP V1/V2 + JSONC (ADR-0007, adjudicated A)**: implement dual render/parse with host `mcp_format: auto|v1|v2` (new default V2), JSONC read and fail-closed rewrite for commented `.jsonc`, fixtures/tests/docs. Unlock condition: P0 decision batch implementation. / 0b. **Safe first-sync migration (ADR-0008, adjudicated A)**: detect unmanaged `.opencode/opencode.json`/`.mcp.json` entries, fail closed exit 2 with names, add explicit `adopt --from-opencode`/`--from-mcp` import, `sync --force` only override, tests/docs. Unlock...
<!-- END:agents-memory -->

## Commit Rules (Mandatory)

- Follow [docs/commit-conventions.md](docs/commit-conventions.md): `<type>(<scope>): <subject>` (scope optional), allowed types `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`; English lowercase imperative subject, concrete, no trailing period, subject <= 72 chars (header <= 100).
- Body explains what/why and records actual validation commands/results (required by default per `.commitlint.json`; lines <= 100 chars); footers only as supported (`BREAKING CHANGE:`/`Refs:`/`Closes:` etc.); no AI/tool signature trailer unless explicitly requested.
- One logical change per commit; no build artifacts, caches, secrets or `.agents/mcp.local.json`. AI agents must follow the same rules, run related checks, and never use `--no-verify`.
- Install hooks once per clone: `./scripts/install-hooks.sh` (sets `core.hooksPath=.githooks`). Validate messages with `python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG` or `--stdin`.

## Development Conventions

- Edit only `agents_kit/`, `packs/`, `templates/`, `scripts/`, `tests/`, `.agents/`, and docs; never commit build artifacts (`dist/`, `*.pyz`) or generated caches.
- Run: `PYTHONPATH=. python3 -m agents_kit --repo . ...` or `./scripts/agents-kit --repo . ...`; tests: `python3 -m unittest discover -s tests`; MCP generated layer: `PYTHONPATH=. python3 -m agents_kit --repo . sync` then `check --json`.
- Stay Python 3.8 compatible: no `match`, no runtime `X | Y` unions, no runtime `list[str]` annotations; use `typing` or `from __future__ import annotations` where needed.
- Standard library only; new third-party dependencies require owner approval.
- Do not introduce TUI/WebUI, SQLite, daemon, MCP gateway, LSP bridge or memory storage engine.
- Do not introduce `.outrigger/` or a second config system into consumer repos; `.agents/` is the single source of truth.
- Change protocol first (`PROTOCOL.md` + ADR), then implementation and tests.
- Documentation default language is English; update both English and `zh-CN` mirrors for user-facing docs. Keep CLI strings in the `agents_kit/i18n.py` catalog with `en` and `zh-CN`.
- Cross-platform: keep POSIX `.sh` and Windows `.cmd` wrappers over Python cores; use `sys.executable`/`os.pathsep` in tests; do not hardcode `/bin/...` or unconditional POSIX assumptions.
- `--repo PATH` selects the target project (default cwd, must exist); it differs from P-mode `--source/--target-root/--targets` and `AGENTS_KIT_DEV` (implementation selection). `AGENTS_KIT_FORBID_DEV=1` refuses `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`; dev mode never writes `.agents/kit.lock`.

## Boundaries

- Do not commit, push or publish releases unless the owner explicitly asks.
- Do not modify consumer repositories; verify with read-only `--repo check/status`, perform write tests in temporary copies/worktrees first.
- Never store real secrets, intranet tokens or `.agents/mcp.local.json` in this repo.
- Never weaken or bypass a gate/test/hook; root AGENTS marker regions (`agents-skills`/`agents-memory`) are generated by `sync`, and stale generated host outputs require `sync --prune`.

## Verification Checklist

- `./scripts/agents-kit --repo . check --json` (or `PYTHONPATH=. python3 -m agents_kit --repo . check --json`)
- `python3 -m agents_kit --version`
- `PYTHONPATH=. python3 -m agents_kit status --json`
- `PYTHONPATH=. python3 -m agents_kit --lang zh-CN status --json`
- `python3 -m unittest discover -s tests`
- `python3 scripts/check-doc-links.py`
- `python3 scripts/commit-lint.py --message-file <message-file>` for every commit
