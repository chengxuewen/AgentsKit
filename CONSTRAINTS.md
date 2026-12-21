# CONSTRAINTS

English | [简体中文](CONSTRAINTS.zh-CN.md)

> Hard constraints for the AgentsKit repository. Read before changing; changes violating these must not be merged.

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

## Prohibited

- Do not reintroduce full AgentOutrigger control-plane scope (Basic Memory adapter, write locks, leases, MCP gateway, LSP bridge, cdylib, WebUI).
- Do not change the repository license or remote without confirmation.
- Do not skip tests or claim pass from manual inspection alone.
