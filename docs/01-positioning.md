# 01 · Definition and Positioning

English | [简体中文](zh-CN/01-positioning.md)

## One-line definition

**AgentsKit** is a repo-local agent governance single-source toolkit: declare rules, skills, roles, MCP and memory templates under `.agents/`, deterministically render them into host configs, and keep them drift-free with read-only gates.

## Naming

| Layer | Name |
|---|---|
| Repo / PyPI distribution | `agents-kit` |
| Python package | `agents_kit` |
| CLI command | `agents-kit` |
| Display name | AgentsKit |
| Repository URL | <https://gitee.com/chengxuewen/AgentsKit.git> |

We do not use `AgentOutrigger` for the current tool: that name belongs to the earlier full control-plane design, which was judged too heavy. `AgentsServo` would mislead users into expecting a daemon/service. AgentsKit matches the actual shape: `.agents/` + toolkit.

## Background and Investigation Findings (2026-12)

Read-only investigation covered local Orca workspaces/plugins/bots and 7 active repos on 6 connected remote servers: ModuKit, OpenDIADS, PolyOrch, OmniLet, MSRCS, ms_rtc main + 3 worktrees, and the MediaServo submodule.

Key facts:

1. **Existing system covers ~70% of the original idea**: repositories already have `.agents/` single-source + `sync/check/status` + pre-commit/CI gates + role rendering + MCP pin/launcher/checks + memory template/digest gates + LSP wrappers.
2. **Duplication, not a blank slate**: the same toolchain is forked 6 times with divergent target paths/schemas (`targets[]` vs `hosts[]`), MCP launchers and layout conventions.
3. **OpenCode is the only agent actually used**: projects have no project-level `.claude/`, `.cursorrules`, `.codex/`; `claude`, `codex`, `cursor` are not installed locally; existing `forbidden_paths` explicitly ban `.claude/skills` and `.cursor/skills`.
4. **Concrete drift**: `ms_rtc` worktree `talk` differs in `.agents/memorys/status.md` from main/auth/deck; `deck` is missing `.mcp.json`; MediaServo memory is ~931 KB tracked per branch; `.serena/memories` and `.codegraph` form extra index copies.
5. **Orca does not own project-level config**: Orca manages bot home `AGENTS.md`/`CLAUDE.md`/skills links, agent hooks, workspaces and tasks; Orca's MCP registry is nearly empty (one host has `context7`, 0 workspaces enabled).

Conclusion: **do not launch the full AgentOutrigger control plane; converge the existing `.agents/` toolchain into one shared Python CLI: AgentsKit.**

## Goals

- One-command `agents-kit init` gives a new project a complete `.agents/` skeleton with working configs.
- Skill/rule updates are maintained once and distributed to all onboarded repos via `upgrade`/`sync`.
- One targets schema and one rendering/validation implementation replaces 6 copied scripts.
- Gates produce identical results locally, in CI and on offline SSH hosts.
- Python 3.8+ standard library, zero third-party deps, offline-capable.
- Explicit dev override for iterating on AgentsKit while guaranteeing reproducible CI/production.

## Non-goals

- ❌ Agent runtime or session hosting
- ❌ Bundled memory engine/storage backend or vendored Basic Memory/ReMe code (external MCP backends only via `targets.json.memory`, ADR-0027)
- ❌ SQLite write locks, leases, inbox/accept, content_hash, JSONL audit
- ❌ MCP gateway (mcphub/Argus) or policy interceptor
- ❌ LSP bridge / `lsp-cli` wrapper
- ❌ Standalone TUI / WebUI / static export / daemon
- ❌ cdylib plugin extensions, cross-host migration
- ❌ Self-built Claude Code / Cursor / Codex format adapters (future via `rulesync` / `ruler`)
- ❌ Introducing `.outrigger/` or a second config root in consumer repos

## Boundary Principles

- **Generate and validate only**: no execution, no storage, no network proxy.
- **Host-first**: OpenCode + project `.mcp.json`; other adapters disabled by default or optional.
- **Deterministic**: identical input → byte-identical output; generated files omit kit version.
- **Read-only gates**: `check/status/doctor` never write, access network or execute project scripts.
- **Explicit upgrades**: only released `upgrade` writes `kit.lock`; dev mode never touches lock.
- **Multilingual**: default English, switchable to Simplified Chinese (`--lang zh-CN` / `AGENTS_KIT_LANG=zh-CN`; docs mirrors `*.zh-CN.md` / `docs/zh-CN/`).
