# ADR-0006: Commit Conventions and Repository Self-Governance

- Status: Accepted (2026-12)
- Related: [docs/commit-conventions.md](../commit-conventions.md), [AGENTS.md](../../AGENTS.md), [.agents/targets.json](../../.agents/targets.json)

## Context

AgentsKit is both a governance toolkit and a repository that should dogfood its own `.agents/` model. The initial local commit mixed the whole repository import, MCP lifecycle and documentation in one unpushed commit with only a short header and no body/validation record. Contributors and AI agents need an explicit, enforceable commit contract instead of ad-hoc messages. Community references (Conventional Commits 1.0.0, Angular commit guidelines, commitlint, gitlint, Kubernetes commit guidelines and Pro Git) agree on structured headers, concise imperative subjects, explanatory bodies and clear footers, but differ in tooling and exact limits.

## Decision

1. Adopt `<type>(<scope>): <subject>` with the documented type set (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `build`, `ci`, `perf`, `revert`, `style`) and optional lowercase module scope.
2. Require English ASCII lowercase imperative subjects (<= 72 chars, no trailing period, no vague phrases), body explaining what/why with truthful validation (required by default, configurable), and recognized footers (`BREAKING CHANGE:`/`BREAKING-CHANGE:`, `Refs:`, `Closes:`, `Fixes:`, optional trailers). No mandatory AI/tool signature.
3. Enforce locally with stdlib-only `scripts/commit-lint.py`, `.commitlint.json`, `.githooks/commit-msg`, `.githooks/pre-commit` and `scripts/install-hooks.sh`; document research and sources in English/zh-CN `docs/commit-conventions.md`. AI commits follow the same rules and never bypass hooks.
4. Initialize this repository's own `.agents/` governance tree: `targets.json` (schema 3, OpenCode + project hosts, other hosts disabled), `mcp.json` (schema 2: codegraph/serena enabled, playwright/mcap disabled), rules, skills, role cards, real memory files, and generated MCP layer via `agents-kit sync`/`check`.
5. Keep `.agents/` as the single source of truth. Because v0.1.0 `sync` renders only the MCP layer, AGENTS marker regions (`agents-skills`, `agents-memory`) are manually maintained and explicitly marked as such until non-MCP rendering is implemented and tested; do not claim placeholder surfaces are complete.
6. Rewrite only unpublished commit messages to the new convention while verifying original tree hashes remain unchanged; never rewrite published history.

## Consequences

- Commit quality is machine-checkable offline and cross-platform; trivial commits can opt out of body via config, while repository policy requires bodies by default.
- Hooks add lightweight local checks on each commit; `--no-verify` is prohibited by policy.
- The repository now exercises its own `.agents/` layout and MCP commands, exposing gaps (non-MCP sync/gates) honestly in memory/docs for follow-up work.
- Adding new commit rules/types requires updating the linter, tests, `.commitlint.json` and both English/zh-CN convention docs together.
