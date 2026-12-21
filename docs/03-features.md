# 03 · Feature Modules and Scope

English | [简体中文](zh-CN/03-features.md)

## Feature Overview

| Module | Responsibility | MVP | Later |
|---|---|---|---|
| Packs | Curated built-in presets: 22 common rules + 16 language/domain rule packs (105 rule files), 46 skills, 26 expert roles with output/stop contracts, 10 declarative teams with stop/handoff metadata, 5 memory templates, `index.json`, 5 profiles, optional namespace policy, MCP pin catalog and default targets (see [packs/README.md](../packs/README.md)); `packs install` materializes profiles/packs into `.agents/` with conflict-safe lock bookkeeping; `--adopt` records explicit local overrides and this repo self-hosts its declared packs via `.agents/kit.lock` (ADR-0024) | ✅ | Independent pack versions / pack upgrade / optional/domain pack content |
| Scaffolding | `init` creates `.agents/`, root docs, host base configs, hook hints | ✅ | More language packs |
| Migration | `adopt --check/--write` detects legacy target paths/schemas | ✅ | Legacy script cleanup guidance |
| Multi-workspace | Explicit `.agents/workspace.json` manifest (`members/parent/inherit`), fail-closed validation, aggregated root-owned generated layer, local memory + read-only ancestor summaries, inheritance-aware `workspace list/validate/check/sync`, child-write containment, symlink-source rejection, `sync/workspace sync --prune` | ✅ | `workspace init/adopt`, shared-memory promotion, workspace-level upgrade/lock |
| Renderer | `.agents/` → Generated Layer per host + root AGENTS marker regions, stale detection/`--prune`, idempotent deterministic | ✅ | More adapters |
| Host adapters | `opencode` (native skills + v2 `permissions` agents), `project` (`.mcp.json`), `codebuddy` (rules `.md` + `paths:`/skills/agents), `qoder` (rules/skills/agents); configurable `delivery` (`native|copy|symlink`); source symlink rejection | ✅ | Claude/Cursor/Codex via rulesync/ruler |
| Gates | drift, skills, rules, memory, mcp, nested | ✅ | `--strict`, extended reports |
| Status/doctor | `status --json`, `doctor` | ✅ | Orca read-only panel consuming status |
| Upgrade | `upgrade --to VERSION`, lock-hash 3-way merge, conflict report | ⚠️ placeholder (exit 2) | Pack 3-way upgrade, remote packs |
| Git integration | `check --staged`, `--worktrees`, submodule P-mode | ⚠️ `--nested`/P-mode implemented; `--staged`/`--worktrees` reserved (exit 2) | Staged/worktrees snapshots |
| Distribution/override | Versioned artifacts, cache, offline wheel/vendor, dev override, `FORBID_DEV` | ✅ | `dev-remote` helper, auto release CI |
| Localization | CLI messages/help + docs in English (default) and zh-CN | ✅ | Additional locales / locale-aware seed packs |
| MCP lifecycle | Built-in schema 2 catalog (4 servers), `.agents/mcp.json` schema 2 selection/overrides/custom entries, `mcp list/status/enable/disable`, `init --mcp`, launcher dispatch, `.mcp.json` + opencode `mcp` rendering, `mcp` gate; legacy schema 1 read/migration | ✅ | MSRCS `mcp-cli` setup/sync/index equivalents; richer probes |
| Memory | Cold `.agents/memorys/*.md` canonical templates + numbering/ownership/quota/digest gates; optional standalone reference sidecar `scripts/agents/memory-cache.py` (SQLite FTS5 disposable cache, staging proposals, not imported/packaged by core); external engines optional via MCP recipes (ADR-0026, [10-memory-architecture.md](10-memory-architecture.md)) | ✅ | Additional external-engine evaluations (Mem0/Graphiti/Cognee/Letta); shared `.agent-memory` experiment (separate assessment) |
| TUI/WebUI | None | ❌ | Optional Orca read-only panel |
| MCP gateway/LSP bridge/storage engine/locks/leases | None | ❌ | Not planned |

## MVP Deliverables

1. `agents-kit init --languages ... --hosts opencode,project [--mcp ...]`: MCP-complete skeleton runnable on Python 3.8+ (explicit 4 built-ins + cross-platform launcher core `scripts/agents/mcp-launch.py` with `.sh`/`.cmd` wrappers).
2. `agents-kit sync`: render MCP `.mcp.json` + OpenCode `mcp` (preserving non-MCP keys), enabled-host adapter outputs (OpenCode v2 agents, CodeBuddy `.md` rules/skills/agents, Qoder rules/skills/agents) with read-only permission downgrade, and root AGENTS marker regions; stale cleanup via `--prune`; idempotent.
2a. `agents-kit packs install`: materialize selected profiles/pack ids from embedded `packs/` into `.agents/`, update `targets.json.packs` and `kit.lock` pack ledger with conflict-safe semantics; `--adopt` records existing differing files as explicit `overridden: true` overrides and installs missing pack files.
3. `agents-kit check`: read-only drift/skills/rules/memory/MCP checks; exit codes 0/1/2.
3a. `agents-kit mcp list/status/enable/disable`: catalog/selection/dependency/consistency inspection and config-only toggling.
4. `agents-kit status --json`, `doctor`.
5. Unified `.agents/targets.json` schema 3 and `.agents/kit.lock`.
6. `agents-kit adopt --check` detects 4 legacy target paths and `targets[]`/`hosts[]`.
7. Distribution/override protocol: dev override env vars, `FORBID_DEV` refusal, cache resolution skeleton, release build script.
8. Localization: `i18n.py` catalog with `en` (default) and `zh-CN`; CLI `--lang` / `AGENTS_KIT_LANG`; English primary docs + zh-CN mirrors.
9. Tests: stdlib unittest; at least one fixture covering P-mode and drift rejection.

## Later (On Demand)

- `workspace init/adopt`, `packs list/info`, docs EN/ZH parity check, commit-range lint; `claude`/`cursor`/`codex` contract adapters if needed; remote signed packs.
- `upgrade` 3-way merge and `.rej` output.
- `check --staged` using git index snapshot; `--worktrees`; `--nested` report.
- Extended MCP pin/launcher probes and setup helpers (from MSRCS `scripts/gate-mcp.py`, `scripts/mcp-cli.py`), keeping kit out of the MCP gateway/install business.
- Personal/global skill install (Superpowers-style `agents-kit user install`, optional).
- Orca plugin read-only status panel (reads `status --json`).

## Explicitly Dropped / Not Planned

- Rust rewrite (revisit only if single-binary distribution becomes necessary).
- Ratatui TUI, WebUI, static export, daemon.
- Basic Memory adapter in core (optional external read-only MCP tool recipe only, ADR-0026), OKF/MIF/UMP/OMP standards, SQLite write locks, leases, inbox/accept, content_hash, JSONL audit.
- MCP gateway (mcphub/Argus), LSP bridge, lsp-cli.
- Self-built Claude Code / Cursor / Codex adapters (not used; existing repos' `forbidden_paths` ban `.claude/skills` and `.cursor/skills`).
- cdylib plugin extensions, cross-host migration.
