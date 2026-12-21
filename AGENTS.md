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
- **Skills**: [self-governance](.agents/skills/self-governance/SKILL.md), [repo-audit](.agents/skills/repo-audit/SKILL.md)
- **Roles**: [code-reviewer.md](.agents/agents/code-reviewer.md) (`read_only: true`), [maintainer.md](.agents/agents/maintainer.md)
- **Memory**: [status.md](.agents/memorys/status.md), [conventions.md](.agents/memorys/conventions.md), [decisions.md](.agents/memorys/decisions.md), [pitfalls.md](.agents/memorys/pitfalls.md), [backlog.md](.agents/memorys/backlog.md)
- **Config**: [.agents/targets.json](.agents/targets.json) (schema 3), [.agents/mcp.json](.agents/mcp.json) (schema 2)
- **Generated MCP layer**: [`.mcp.json`](.mcp.json), [`.opencode/opencode.json`](.opencode/opencode.json), launcher files `scripts/agents/mcp-launch.{py,sh,cmd}`
- **Built-in presets**: [`packs/`](packs/README.md) — 22 common rules + 16 language/domain rule packs (105 rule files), 44 skills, 26 expert roles with output/stop contracts, 10 declarative teams with stop/handoff metadata, 5 memory templates, [`index.json`](packs/index.json), 5 reference-closed profiles, optional namespace policy, and [`EVALUATION.md`](packs/EVALUATION.md); attribution in [packs/NOTICE.md](packs/NOTICE.md), decisions in [ADR-0017](docs/adr/0017-built-in-preset-library.md), [ADR-0018](docs/adr/0018-preset-expansion-phase-two.md) and [ADR-0019](docs/adr/0019-packs-install-and-multihost-adapters.md). Install with `agents-kit packs install <profile|pack-id...>`.
- **Local-only**: `.agents/mcp.local.json` is runtime-only, ignored by git, and must never be committed or rendered.

<!-- BEGIN:agents-skills -->
### Skills Index

| Skill | Purpose |
|---|---|
| [`self-governance`](.agents/skills/self-governance/SKILL.md) | Maintain `.agents/` sources, MCP generated layer, commit policy, hooks and docs safely |
| [`repo-audit`](.agents/skills/repo-audit/SKILL.md) | Read-only whole-repository audit producing evidence-backed findings |
<!-- END:agents-skills -->

<!-- BEGIN:agents-memory -->
### Memory Digest

- **Status**: v0.1.0; MCP lifecycle, `packs install` source materialization, OpenCode/CodeBuddy/Qoder adapters, explicit multi-workspace manifest (`workspace list/validate/check/sync`), cross-platform launchers, commit lint/hooks, self-governance gates, CI workflow/full pre-commit suite, curated presets, `.python-version`/`AGENTS_KIT_PYTHON` wrappers, convenience scripts (`verify`/`build-release`/`install-hooks.cmd`), self-contained pyz/wheel packaging (`resources.py` + embedded `_assets`) and `dev install-cache` are implemented; root AGENTS marker rendering, staged/worktrees flags, `upgrade` and public release feed upload remain placeholders.
- **Decisions**: ADR-0001 narrow scope (no full AgentOutrigger), ADR-0002 Python 3.8+ stdlib CLI, ADR-0003 `.agents/` single source, ADR-0004 immutable artifacts/dev override/FORBID_DEV, ADR-0005 English default + zh-CN, ADR-0006 commit conventions + self-governance, ADR-0007 OpenCode V1/V2 dual MCP format + JSONC fail-closed, ADR-0008 fail-closed first-sync MCP migration + explicit import and ADR-0009 offline fail-closed launcher preflight + explicit fetch opt-in and ADR-0010 generic launcher core + generated catalog snapshot separation and ADR-0011 cross-platform launcher wrapper semantic equivalence + platform warning and ADR-0012 top-level pack/template authoring source + build-time embedded package resources + loader/parity tests and ADR-0013 unimplemented CLI flags explicit exit-2 rejection with help labels and ADR-0014 `.agents/mcp.local.json` launcher-runtime + check-read-only leak scan boundary and ADR-0015 CI authoritative quality gates + optional lightweight local hooks and ADR-0016 v0.2 manual AGENTS markers + lightweight self-governance validation with v0.3 full non-MCP RenderPlan rendering (accepted, implementation pending), ADR-0017 curated built-in preset library with layered rules/skills/experts/teams/memory templates, provenance and validation (implemented), ADR-0018 preset phase two with expanded skills/rules/roles/teams, role/team contracts, index/profiles, optional namespace and quality gates (implemented). ADR-0019 `packs install` + OpenCode/CodeBuddy/Qoder adapter rendering with delivery modes and read-only permission downgrade (implemented), ADR-0020 explicit `.agents/workspace.json` multi-workspace manifest with aggregated root-generated layer, read-only child sources/ancestor memory and fail-closed workspace commands (implemented).
- **Pitfalls**: pre-validate all writes before writing; run `sync`/`check` after changing MCP selection; `local-mcap` needs a project provider or explicit command; never render `.agents/mcp.local.json`; platform-specific launcher wrappers; keep checkout complete (`packs/` + `templates/`) for source runs/builds (packaged artifacts embed `_assets`); never bypass hooks or rewrite published history.
- **Backlog**: root AGENTS marker rendering, staged/worktrees flag implementations, `upgrade`/3-way merge for pack files, shared-memory promotion/workspace-level upgrade/lock, public release feed/CI upload, expanded commit-range lint.
> Note: `agents-skills`/`agents-memory` regions above are **manually maintained** in v0.1.0 because `sync` renders MCP + host adapters but not root marker regions; keep them consistent with `.agents/` until marker rendering is implemented and tested.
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
- Never weaken or bypass a gate/test/hook; root AGENTS marker rendering is still a manual placeholder, do not claim otherwise.

## Verification Checklist

- `./scripts/agents-kit --repo . check --json` (or `PYTHONPATH=. python3 -m agents_kit --repo . check --json`)
- `python3 -m agents_kit --version`
- `PYTHONPATH=. python3 -m agents_kit status --json`
- `PYTHONPATH=. python3 -m agents_kit --lang zh-CN status --json`
- `python3 -m unittest discover -s tests`
- `python3 scripts/check-doc-links.py`
- `python3 scripts/commit-lint.py --message-file <message-file>` for every commit
