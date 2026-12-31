# 03 · Feature Modules and Scope

English | [简体中文](zh-CN/03-features.md)

## Feature Overview

| Module | Responsibility | MVP | Later |
|---|---|---|---|
| Packs | Curated built-in presets: 22 common rules + 16 language/domain rule packs (105 rule files), 58 skills (8 thin workflow entry skills + 50 specialist skills, ADR-0037), 27 expert roles with output/stop contracts, 10 declarative teams with stop/handoff metadata, 6 memory templates, `index.json`, 6 reference-closed profiles (including `product-delivery` for the solo six-phase workflow), optional namespace policy, MCP pin catalog and default targets (see [packs/README.md](../packs/README.md)); `packs list`/`packs info` provide read-only catalog/closure/file inspection; `packs install` materializes profiles/packs into `.agents/` with conflict-safe lock bookkeeping and workflow dependency closure; `--declared` refreshes packs declared in `targets.json`; `--adopt` records explicit local overrides; `--dry-run --diff` shows upstream changes versus overrides; `check` warns `PACK_SOURCE_UPDATED` when pack sources outpace materialized copies/override baselines; `status --json.lock.packs_health` classifies clean/stale/modified/missing/overridden/override_source_updated/source_unavailable; project-specific rules live in `.agents/rules/agentskit/`; this repo authors built-in rule/skill/role/team content once under `.agents/`, keeps `packs/` thin (catalog/profiles/templates/metadata), and release builds assemble complete logical `packs/` assets with fail-closed source/symlink/index checks (ADR-0024/ADR-0028/ADR-0029/ADR-0030) | ✅ | Independent pack versions / optional/domain pack content |
| Scaffolding | `init` creates `.agents/` config (`targets.json`, `mcp.json`, local override example), launcher files and declared initial rule packs, and ensures `.cache/agents-kit/` is ignored in `.gitignore`; `--with-hooks` writes executable `.githooks/pre-commit` (refuses overwrite); `--with-root-docs` creates a minimal root `AGENTS.md` with generated markers (refuses overwrite); root docs/host configs are generated/updated by `sync` | ✅ | More language packs |
| Migration | `adopt --check/--write` detects legacy target paths/schemas; `--from-opencode`/`--from-mcp` import unmanaged generated MCP entries into schema-2 `.agents/mcp.json` | ✅ | Legacy script cleanup guidance |
| Multi-workspace | Explicit `.agents/workspace.json` manifest (`members/parent/inherit`), `workspace init` root bootstrap, read-only-by-default discovery `workspace adopt --check/--write` (deterministic ids/parents, default-all inherit, skipped symlink sources, no overwrite), root `.agents/workspace.lock` snapshot via `workspace lock`, explicit atomic `workspace upgrade` across initialized members (source-only skipped, incomplete blocked, transactional rollback, workspace-prefixed `.rej`), explicit `workspace promote-memory` (plan default, idempotent merge / forced copy, fail-closed conflicts, guarded target-only memory writes), member lock/pack drift + ledger validation in `workspace check`, fail-closed validation, aggregated root-owned generated layer, local memory + read-only ancestor summaries, inheritance-aware `workspace list/validate/check/sync`, child-write containment, symlink-source rejection, `sync/workspace sync --prune` | ✅ | Upstream AGENTS worker coordination |
| Renderer | `.agents/` → Generated Layer per host + root AGENTS marker regions, stale detection/`--prune`, idempotent deterministic | ✅ | More adapters |
| Host adapters | `opencode` (native skills + v2 `permissions` agents), `project` (`.mcp.json`), `codebuddy` (rules `.md` + `paths:`/skills/agents), `qoder` (rules/skills/agents); configurable `delivery` (`native\|copy\|symlink`); source symlink rejection | ✅ | Claude/Cursor/Codex via rulesync/ruler |
| Gates | drift, skills, rules, memory, mcp, nested | ✅ | `--strict`, extended reports |
| Status/doctor | `status --json`, `doctor` | ✅ | Orca read-only panel consuming status |
| Upgrade | `upgrade --to VERSION [--dry-run] [--write-rejects] [--json]`, lock-hash 3-way plan/apply for packs + mapped `lock.files` templates, durable transactional journal/rollback, override/conflict/version plan (ADR-0039) | ✅ Plan/apply/opt-in `.rej` implemented (known template targets mapped; `packs install` records matching templates; caught-failure rollback and crash journal; unknown `lock.files` paths fail closed) | Remote packs |
| Crash recovery | Repo-local durable write-ahead transaction journal under `.cache/agents-kit/transaction/` (fsynced backups + active/committed manifest before first mutation), read-only-by-default `recover [--write] [--json]` validated restore/cleanup and corrupt fail-closed, `check`/workspace check `TRANSACTION_JOURNAL_PENDING`/`INVALID` findings (ADR-0043) | ✅ Implemented | Concurrent-writer coordination, automatic recovery hooks |
| Git integration | `check --staged`, `check/sync --worktrees`, submodule P-mode | ✅ `--nested`/P-mode/`--staged` (temp index snapshot) and `check/sync --worktrees` implemented; `-v/--verbose` diagnostics | Deeper worktree orchestration |
| Distribution/override | Versioned artifacts, cache, offline wheel/vendor, dev override, `FORBID_DEV` | ✅ | `dev-remote` helper, auto release CI |
| Localization | CLI messages/help + docs in English (default) and zh-CN | ✅ | Additional locales / locale-aware seed packs |
| MCP lifecycle | Built-in schema 2 catalog (4 servers), `.agents/mcp.json` schema 2 selection/overrides/custom entries, `mcp list/status/enable/disable` with fetch mode, `init --mcp`, launcher dispatch (offline by default: project-local installs/offline preflight; explicit `allow_fetch: true` enables fetch, `AGENTS_KIT_MCP_OFFLINE=1` forces offline), `.mcp.json` + OpenCode V1/V2 `mcp_format` rendering (V2 default, JSONC read + fail-closed comment rewrite), unmanaged-entry fail-closed sync with `adopt --from-*` import/`--force`, `mcp` gate; legacy schema 1 read/migration; root `agents-mcp` guidance router and standalone read-only usage report/rollout ([ADR-0046](adr/0046-mcp-guidance-and-usage-audit.md), [docs/14 recipe](14-recipes-and-troubleshooting.md#mcp-usage-report-read-only-advisory)) | ✅ | MSRCS `mcp-cli` setup/sync/index equivalents; richer probes |
| Memory | Cold `.agents/memorys/*.md` canonical templates + presence/non-empty gate; optional `targets.json.memory` backend selection (`basic-memory` default, `reme`, `sqlite-fts5`, `markdown`, `none`) with `init --memory`, derived MCP server entry + tiny `AGENTS.md` router, and cache assets (Basic Memory mirror or stdlib sidecar with stdio MCP `serve`); optional `memory_lint.profile=structured` checks IDs/chunks/index/citations/size/evidence/digest; switching via config + `sync`; no memory subcommand tree and no engine in core (ADR-0026/ADR-0027/ADR-0052, [10-memory-architecture.md](10-memory-architecture.md)) | ✅ | Additional external-engine evaluations (Mem0/Graphiti/Cognee/Letta); shared `.agent-memory` experiment (separate assessment) |
| External ecosystem scan | Repo tooling: `scripts/ecosystem_scan.py` (modules under `scripts/ecosystem_scanner/`) + wrappers + `.agents/ecosystem-sources.json` deterministic scan of external skill/agent repos (revision/license/plugin signals/skills/agents/teams/rules/scripts/docs/risk patterns/overlap via this catalog+aliases) into git-ignored JSON/Markdown reports; `--offline`/`--strict`; `ecosystem-scan` skill workflow + external periodic scheduling; no fetched-code execution, no core CLI/network/daemon (ADR-0035) | ✅ | Optional packs / richer semantic scoring via agent workflow |
| TUI/WebUI | None | ❌ | Optional Orca read-only panel |
| MCP gateway/LSP bridge/storage engine/locks/leases | None | ❌ | Not planned |

## MVP Deliverables

1. `agents-kit init --languages ... --hosts opencode,project [--mcp ...]`: MCP-complete skeleton runnable on Python 3.8+ (explicit 4 built-ins + cross-platform launcher core `scripts/agents/mcp-launch.py` with `.sh`/`.cmd` wrappers).
2. `agents-kit sync`: render MCP `.mcp.json` + OpenCode `mcp` (V2 default/V1 policy/JSONC compatibility, unmanaged fail-closed unless `--force`; preserving non-MCP keys), enabled-host adapter outputs (OpenCode v2 agents, CodeBuddy `.md` rules/skills/agents, Qoder rules/skills/agents) with read-only permission downgrade, and root AGENTS marker regions; stale cleanup via `--prune`; idempotent.
2a. `agents-kit packs list`/`packs info`: read-only catalog listing/filtering and profile/pack detail (closure, required_by, profiles, resolved files); `agents-kit packs install`: materialize selected profiles/pack ids (or all ids declared in `targets.json` with `--declared`) from logical `packs/` assets (checkout `.agents/` authoring content; assembled embedded `packs/` tree in releases) into `.agents/`, update `targets.json.packs` and `kit.lock` pack ledger with conflict-safe semantics; `--adopt` records existing differing files as explicit `overridden: true` overrides and installs missing pack files; `--dry-run --diff` also shows upstream-vs-local unified diffs for overrides whose upstream changed; `check` reports `PACK_SOURCE_UPDATED` warnings for stale materialized copies/override baselines; refresh with `packs install --declared`; `status --json` adds read-only `lock.packs_health` (clean count + stale/modified/missing/overridden/override_source_updated/source_unavailable paths); `packs install` honors `targets.forbidden_paths`.
3. `agents-kit check`: read-only drift/skills/rules/memory/MCP checks; exit codes 0/1/2.
3a. `agents-kit mcp list/status/enable/disable`: catalog/selection/dependency/consistency inspection and config-only toggling.
4. `agents-kit status --json`, `doctor`.
5. Unified `.agents/targets.json` schema 3 and `.agents/kit.lock`.
6. `agents-kit adopt --check` detects 4 legacy target paths and `targets[]`/`hosts[]`.
7. Distribution/override protocol: dev override env vars, `FORBID_DEV` refusal, cache install, self-contained release build script.
8. Localization: `i18n.py` catalog with `en` (default) and `zh-CN`; CLI `--lang` / `AGENTS_KIT_LANG`; English primary docs + zh-CN mirrors.
9. Tests: stdlib unittest; at least one fixture covering P-mode and drift rejection.

## Later (On Demand)

- `claude`/`cursor`/`codex` contract adapters if needed; remote signed packs.
- Automatic `lock.files` tracking for templates not created/matched by the kit (existing mapped entries upgrade through `upgrade`).
- Extended MCP pin/launcher probes and setup helpers (from MSRCS `scripts/gate-mcp.py`, `scripts/mcp-cli.py`), keeping kit out of the MCP gateway/install business.
- Personal/global skill install (Superpowers-style `agents-kit user install`, optional).
- Orca plugin read-only status panel (reads `status --json`).

## Explicitly Dropped / Not Planned

- Rust rewrite (revisit only if single-binary distribution becomes necessary).
- Ratatui TUI, WebUI, static export, daemon.
- Bundled Basic Memory/ReMe code or any memory engine inside core (external MCP backends only via `targets.json.memory`, ADR-0026/ADR-0027), OKF/MIF/UMP/OMP standards, SQLite write locks, leases, inbox/accept, content_hash, JSONL audit.
- MCP gateway (mcphub/Argus), LSP bridge, lsp-cli.
- Self-built Claude Code / Cursor / Codex adapters (not used; existing repos' `forbidden_paths` ban `.claude/skills` and `.cursor/skills`).
- cdylib plugin extensions, cross-host migration.
