# CONSTRAINTS

English | [简体中文](CONSTRAINTS.zh-CN.md)

> Hard constraints for the AgentsKit repository. Read before changing; changes violating these must not be merged.
>
> Canonical project-specific rules live under [`.agents/rules/agentskit/`](.agents/rules/agentskit/constraints.md) and are summarized here; [`.agents/rules/common/`](.agents/rules/common/) holds pristine installed pack baseline rules. Commit messages are governed by [docs/commit-conventions.md](docs/commit-conventions.md) and enforced by [scripts/commit-lint.py](scripts/commit-lint.py) + `.githooks/commit-msg`.

## Always-On Core

1. Verify immediately after every change; on failure stop, re-read, restore — never stack a fix on an unverified failure.
2. Never weaken or bypass a gate/test to make a change pass.
3. Never hand-edit a generated layer; fix the source or generator instead.
4. Do not commit, push or publish without explicit owner authorization.
5. Conclusions must carry evidence (command output or file:line); label unverified inferences as speculation.

## Scope Boundaries

- **Is**: Python 3.8+ stdlib CLI, templates/pack distribution, deterministic rendering, read-only validation, explicit upgrades and dev overrides.
- **Is not**: agent runtime, memory engine/storage, SQLite locks/leases/inbox service, MCP gateway, LSP bridge, policy interceptor, TUI/WebUI, daemon.
- Keep `.agents/` as the single source of truth for consumer repos; do not add `.outrigger/` or a parallel config tree.
- Enable only hosts actually in use by default (OpenCode + `project` `.mcp.json`); other adapters must stay disableable and never pretend to work.

## Engineering Constraints

- Standard library only; no third-party runtime dependencies; compatible with Python 3.8 and 3.12.
- `check` / `status` / `doctor` are read-only; no network access, no executing project scripts.
- `sync` never writes `.agents/` source tree, never traverses symlinks, never writes `forbidden_paths`.
- Dev mode must not modify `kit.lock`; when `AGENTS_KIT_FORBID_DEV=1`, dev overrides must be refused.
- Rendering must be idempotent and deterministic; generated files must not embed a specific kit version.
- Never output/commit real secrets, tokens or `.agents/mcp.local.json`.
- Default UI/docs language is English; user-facing changes must add/maintain `zh-CN` translations and keep JSON keys stable English.
- Commit hygiene: follow `type(scope): subject` (English lowercase imperative, subject <= 72 chars, no trailing period), body explaining what/why and actual validation, supported footers only; one logical change per commit; no AI/tool signature trailers unless requested. Never bypass `.githooks` with `--no-verify`; install hooks with `./scripts/install-hooks.sh`.
- Cross-platform: keep POSIX `.sh` and Windows `.cmd` wrappers over shared Python cores; tests must not hardcode `/bin/...` or unconditional POSIX behavior.
- Self-governance dogfooding: this repository's canonical governance lives in `.agents/` (targets, mcp.json, project rules under `rules/agentskit/`, skills, agents, memorys); installed preset files under `rules/common/` and `skills/` stay pristine and refresh with `packs install --declared`. Generated MCP files, host adapters and the `agents-skills`/`agents-memory`/`agents-mcp` regions of `AGENTS.md`/`AGENTS.zh-CN.md` come from `sync`; never hand-edit those regions and use `sync --prune` to remove stale generated host outputs.

## Prohibited

- Do not reintroduce full AgentOutrigger control-plane scope (Basic Memory adapter, write locks, leases, MCP gateway, LSP bridge, cdylib, WebUI).
- Do not change the repository license or remote without confirmation.
- Do not skip tests or claim pass from manual inspection alone.
