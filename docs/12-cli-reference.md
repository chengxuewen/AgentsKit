# 12 · CLI Reference

English | [简体中文](zh-CN/12-cli-reference.md)

> Reference for commands, options, exit codes and JSON output. Task-oriented flows are in [MANUAL.md](../MANUAL.md) and [14-recipes-and-troubleshooting.md](14-recipes-and-troubleshooting.md); normative contracts are in [PROTOCOL.md](../PROTOCOL.md).

## Global Options and Exit Codes

Global options can be placed before or after a subcommand:

```text
--repo PATH       target project root directory (default: cwd; absolute or relative path, must be an
                  existing directory). Selects the project operated on. Distinct from sync/check
                  P-mode overrides --source/--target-root/--targets (relative to --repo) and from
                  AGENTS_KIT_DEV (selects which kit implementation runs). Invalid path exits 2.
--kit-bin PATH    override kit executable/path for dev/debug identity; refused when
                  AGENTS_KIT_FORBID_DEV=1
--lang LOCALE     UI locale: en (default) | zh-CN; also AGENTS_KIT_LANG; --lang wins;
                  unknown locale warns and falls back to en (exit 0)
-v, --verbose     write verbose tool/repo/command diagnostics to stderr (safe with --json); exits 0/2 per command
-V, --version     print agents-kit version and exit 0
-h, --help        localized help (English or zh-CN); also works per subcommand/action
```

Environment variables used by the current implementation/template:

| Variable | Effect |
|---|---|
| `AGENTS_KIT_LANG` | CLI locale (`en` default, `zh-CN`); overridden by `--lang` |
| `AGENTS_KIT_DEV` | Path to AgentsKit checkout; printed as dev banner and shown as `tool.source="dev"` in `status --json`; shim runs from it |
| `AGENTS_KIT_BIN` | Shim/hook executable override; also reported by CLI dev identity (`source="dev"`, `path`) and refused with `AGENTS_KIT_DEV` when `AGENTS_KIT_FORBID_DEV=1` |
| `AGENTS_KIT_FORBID_DEV` | When `1`, forbids `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`; exit 2 |
| `AGENTS_KIT_CACHE` | Cache directory used by the shim template (default `~/.cache/agents-kit`) |
| `AGENTS_KIT_PYTHON` | Interpreter override for sh/cmd wrappers, project shim and MCP launcher wrappers (must be Python >=3.8; checked before running) |
| `AGENTS_KIT_ASSETS` | Override asset root containing the complete logical `packs/` tree and `templates/` (default: embedded package resources, then checkout mapping `.agents/` authoring content under `packs/`) |
| `AGENTS_KIT_MCP_OFFLINE` | Set `1` (or `true`/`yes`/`on`) to force MCP launcher offline mode (disables fetch/install; offline npm cache preflight + `npx --offline` / `pixi --as-is`) |
| `AGENTS_KIT_MCP_CATALOG` | Optional internal override for the MCP catalog JSON path (default `packs/mcp/servers.json` from resources/checkout) |

Exit codes:

| Code | Meaning |
|---|---|
| `0` | Success; `check` clean (or only warnings) |
| `1` | `check` found at least one `error` finding |
| `2` | Usage/config error, invalid `--repo`, unsupported schema, uninitialized project, unknown MCP name, guard violation, or refused dev override |

## init

```text
agents-kit init [--languages LANG[,LANG...]]... [--hosts opencode,project]
                [--with-hooks] [--with-root-docs] [--mcp [<comma-list>|none|all]]
                [--memory [basic-memory|reme|sqlite-fts5|markdown|none]] [--repo PATH]
```

- Creates `.agents/targets.json` schema 3 from `packs/targets/default.json`, enabling only labels listed in `--hosts` (default `opencode,project`).
- `--languages` is repeatable and splits comma values; each adds `rules/<lang>` to `targets.json.packs` and materializes the corresponding rule files under `.agents/rules/<lang>/` (unknown language pack exits 2 before any write).
- `--mcp`: omitted or `--mcp` alone uses catalog `default_enabled` (explicit 4 entries: codegraph/serena enabled, playwright/mcap disabled); `all` enables all 4; `none` disables all 4; comma list enables exactly those built-ins. Unknown name exits 2 before writing.
- `--memory`: omitted = no memory field (legacy behavior); bare `--memory` = `basic-memory`; other values `reme`, `sqlite-fts5`, `markdown`, `none`. Non-`none` backends write `targets.json.memory` and append the five `memorys/*` packs + `skills/memory-curation` to initial packs. Unknown backend exits 2 before writing; run `sync` next to render the derived MCP entry/router/cache assets. Memory guidance is read-only search + direct guarded canonical writes (`.agents/memorys/*.md`; decisions append-only; secret precheck) + explicit refresh; `sync` mirrors `.agents/memorys/**/*.md` recursively but does **not** index: run the project's `memory-index` (e.g. PolyOrch `pixi run --manifest-path .agents/pixi.toml -e default memory-index`) after `sync`. See docs/10-memory-architecture.md.
- Writes `.agents/mcp.json` schema 2, `.agents/mcp.local.json.example`, `.agents/targets.json`, launcher files `scripts/agents/mcp-launch.py` (shared core), `scripts/agents/mcp-launch.sh` (executable POSIX wrapper), `scripts/agents/mcp-launch.cmd` (Windows wrapper), and ensures `.cache/agents-kit/` is ignored in `.gitignore`. All targets are guard-checked before any write.
- `--with-hooks` writes executable `.githooks/pre-commit` (a POSIX shell hook running `agents-kit --repo "$ROOT" check --staged`, or `python3 -m agents_kit` with `AGENTS_KIT_DEV` fallback) and prints the `git config core.hooksPath .githooks` hint. It refuses to overwrite an existing `.githooks/pre-commit` (exits 2 before any writes).
- `--with-root-docs` writes a minimal root `AGENTS.md` via the shared `render_minimal_root_doc` renderer with all three generated marker regions (skills, memory, MCP); run `sync` next to populate them. It refuses to overwrite an existing `AGENTS.md` (exits 2 before any writes).
- Refuses and exits 2 if `.agents/targets.json` or `.agents/mcp.json` already exists.

## adopt

```text
agents-kit adopt [--check|--write] [--from-opencode] [--from-mcp] [--repo PATH]
```

- Default / `--check`: read-only report of targets path/schema and MCP schema (`mcp: .agents/mcp.json [schema 2]` or `[legacy schema 1; migratable to schema 2]`).
- `--write`: migrates legacy targets locations (`scripts/agent-targets.json`, `.agents/agents/targets.json`, `scripts/agents/agent-targets.json`) / `targets[]` shape to `.agents/targets.json` schema 3, and migrates legacy `.agents/mcp.json` schema 1 (`mcpServers`) to schema 2 (`servers`), preserving explicit enabled/disabled selection (built-ins absent from schema 1 are written disabled).
- `--from-opencode` / `--from-mcp`: plan explicit import of unmanaged existing generated MCP entries into `.agents/mcp.json` schema 2 (`enabled`, `type`, `command`, `args`, `url`, `env`; V1/V2 OpenCode shapes supported); catalog built-ins and already-managed entries are skipped, `.agents/mcp.local.json` is never imported. Plan-only by default; `--write` applies; JSON adds `imported` and `import_skipped`; missing source files exit 2.
- Only performs migration/import writes when `--write` is passed without `--check`; writes are guarded/atomic. Does not yet clean up legacy scripts or rewrite non-MCP files.

## packs list

```text
agents-kit packs list [--kind KIND] [--json] [--repo PATH]
```

- Read-only catalog listing; works without an initialized project. `--kind` filters by `rules`, `skill`, `agent`, `team`, `memory` or `config` (plural aliases accepted; unknown kind exits 2).
- Human output prints the 6 profiles and catalog entries; `--json` returns `schema`, `kind` (filter or null), `profiles[]` (`name/description/packs/pack_count`), `entries[]` (`id/kind/path/category/summary/tags/tier/requires` when present), `total` and `counts`.

## packs info

```text
agents-kit packs info <profile|pack-id> [--json] [--repo PATH]
```

- Read-only detail for a profile name (no `/`) or `packs/index.json` pack id. Unknown selector, missing selector or invalid catalog exits 2 with localized errors.
- Profile info shows description, `packs`, `resolved` closure ids and `counts` by kind; pack info shows catalog metadata, `installable` (config entries are not installable), `files[]` (`source` resource path and `.agents/` `destination`) for installable kinds, `required_by` workflow/pack ids and the `profiles` whose closure includes it. `--json` returns the same fields with `type: "profile"|"pack"`.

## packs install

```text
agents-kit packs install <profile|pack-id...> [--only rules,skills,agents,teams,memorys] [--adopt]
                         [--dry-run] [--diff] [--force] [--repo PATH]
agents-kit packs install --declared [--only rules,skills,agents,teams,memorys] [--adopt]
                         [--dry-run] [--diff] [--force] [--repo PATH]
```

- Requires an initialized project (`.agents/targets.json` exists); selectors are built-in profile names (`minimal`, `standard`, `product-delivery`, `frontend`, `backend-security`, `full`) or `packs/index.json` ids (`rules/<pack>`, `skills/<name>`, `agents/<role>`, `teams/<team>`, `memorys/<name>`); `--only` filters by kind. `--declared` selects the pack ids already listed in `.agents/targets.json.packs` (mutually exclusive with positional selectors; exits 2 if none are declared).
- Copies selected files from logical `packs/` assets (`.agents/` in the authoring checkout; embedded `packs/` tree in releases) into `<repo>/.agents/` (`rules/<pack>/**`, `skills/<name>/**`, `agents/*.md`, `teams/*.md`, `memorys/*.md`) byte-safely (binary assets and executable modes preserved when backed by filesystem resources), deduplicates/appends installed ids to `targets.json.packs`, and records `.agents/kit.lock` `packs` (`selected[]` + per-file `{sha256, pack}`; local overrides add `"overridden": true` with the pack baseline hash). In non-dev lock-writing mode it also records/refreshes `lock.files` baselines for existing known kit template outputs (`.agents/mcp.local.json.example`, `.githooks/pre-commit`, `scripts/agents/mcp-launch.py`/`.sh`/`.cmd`) only when they are regular in-repo non-forbidden files matching the running kit target; customized, symlinked, missing or forbidden files stay unmanaged, and existing/unknown `lock.files` entries are preserved. `--dry-run` plans these lock changes without writing; dev mode never modifies `kit.lock`.
- `--adopt` bootstraps an existing customized project: differing regular files are recorded as explicit local overrides and preserved, missing pack files are installed, and `--force` resets an override to upstream pack content. Prefer project-owned rule dirs/files (e.g. `.agents/rules/agentskit/`) over whole-file overrides of pack-managed files; this repository keeps zero pack overrides. Self-hosting in this repository is single-source: edit built-in content once under `.agents/` (rules/skills/agents/teams); `packs/` holds only catalog/profiles/templates/metadata, and the embedded logical `packs/` tree is assembled at release build (ADR-0029). Refresh ledger/metadata with `PYTHONPATH=. python3 -m agents_kit --repo . packs install --declared` (idempotent for same-path single source).
- Conflict policy: identical files are skipped; files whose on-disk hash matches the previous lock hash and belongs to the same pack are safely updated; differing/unknown/cross-pack files and symlink/directory targets are reported as conflicts (exit 1, fail-closed with no writes; symlink/directory and cross-pack conflicts are not forceable) unless `--adopt` records differing regular files as explicit local overrides. Recorded overrides are preserved on later installs and checked out of pack-hash drift; `--force` resets them to upstream. `--dry-run`/`--diff` preview without writing; for overridden files whose upstream pack changed since the recorded baseline, `--diff` also prints an informational unified diff from the local override (`a/... (local override)`) to current upstream (`b/... (upstream <pack>)`) without merging or overwriting. Dev mode never modifies `kit.lock` (prints a warning) and still installs files/targets.
- Unknown selectors, missing initialization, empty filtered selections, `--declared` with positional selectors, and `--declared` with no declared packs exit 2 with localized errors.
- `check` reports `PACK_SOURCE_UPDATED` warnings when current pack content differs from an unmodified managed file or recorded override baseline (warnings do not fail `check`); refresh with `packs install --declared`.

## workspace

```text
agents-kit workspace init     [--id ROOT_ID] [--dry-run] [--json] [--repo PATH]
agents-kit workspace adopt    [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none]
                              [--json] [--repo PATH]
agents-kit workspace lock      [--write] [--json] [--repo PATH]
agents-kit workspace upgrade   [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
agents-kit workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy]
                              [--force] [--write] [--diff] [--json] [--repo PATH]
agents-kit workspace list     [--node ID] [--json] [--repo PATH]
agents-kit workspace validate [--json] [--repo PATH]
agents-kit workspace check    [--node ID] [--json] [--repo PATH]
agents-kit workspace sync     [--node ID] [--dry-run] [--prune] [--diff] [--force] [--json] [--repo PATH]
```

- `workspace init` creates a root-only schema 1 `.agents/workspace.json` (`path: "."`, `parent: null`, `inherit: []`), requires an existing real root `.agents/` directory (run `agents-kit init` for targets/MCP), refuses to overwrite an existing manifest, accepts `--id ROOT_ID` (default: validated repo basename or `root`), and supports `--dry-run`/`--json`. JSON: `repo`, `manifest`, `root_id`, `members`, `dry_run`, `written`.
- `workspace adopt` is read-only by default (`--check`); `--write` creates `.agents/workspace.json` only when absent. It discovers nested non-hidden/non-build directories containing a real `.agents/` directory (symlinked directories skipped; symlinked `.agents/` recorded in `skipped`), sets parent to the nearest discovered ancestor (else root), derives unique deterministic ids from leaf basenames (`-2`, `-3` on collision), rejects case-insensitive duplicate paths or depth > 16, and defaults non-root `inherit` to all surfaces (`mcp,rules,skills,agents,teams`); `--inherit none` writes `[]`, or pass a comma list. Existing manifests are never overwritten: adopt validates and reports them (`manifest_present: true`, `migratable: false`, `valid`, findings, `written: []`; exit 1 on validation errors, 2 on malformed/config errors). JSON includes `repo`, `manifest`, `manifest_present`, `migratable`, `valid`, `root_id`, `members`, `findings`, `skipped`, `would_write`, `written`; writes are guarded/transactional and only touch `.agents/workspace.json` (honoring root `forbidden_paths`). `--check` and `--write` are mutually exclusive.
- `workspace lock` is the read-only-by-default root ledger snapshot command (ADR-0042): it validates the manifest and writes `.agents/workspace.lock` schema 1 (`schema`, `kit_version`, `manifest_sha256`, ordered `members[]` `{id,path,lock_path,lock_present,lock_sha256,kit_version}`) only with `--write` via the guarded transactional plan honoring root `forbidden_paths`; source-only members record `lock_present: false`, `lock_sha256: null`, `kit_version: ""`; malformed member locks exit 2. JSON: `repo`, `lock_path`, `write`, `kit_version`, `manifest_sha256`, `members`, `would_write`, `written`.
- `workspace upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json]` is the explicit workspace upgrade path (ADR-0042): it validates the workspace (manifest + aggregate/MCP), applies the same `--to` assertion and hash-based 3-way per-member planning as `upgrade`, skips source-only members (neither targets nor lock), and blocks members with only one of targets/lock (exit 1, zero writes). Aggregate JSON: `schema`, `dry_run`, `repo`, `manifest`, `workspace_lock_path`, `tool_version`, `target_version`, `dev_mode`, `ok`, `members[]` (planned members keep single-project plan fields plus `id`/`path`/`status`), `skipped[]`, `blocked[]`, `actions[]`, `counts`, `conflicts[]`, `unavailable_packs[]`, `sync_after_apply`; aggregate actions/conflicts add `member`, `member_path`, `member_relative_path` and workspace-relative `path`. Clean apply requires non-dev (dev exit 2), preflights member/root forbidden paths, and writes/deletes all members plus refreshed `.agents/workspace.lock` in one workspace-root `ApplyTransaction` with rollback; applied JSON adds `mode: "apply"`, `dry_run: false`, `applied`, `written`, `deleted`, `workspace_lock_updated` and per-member `applied`/`written`/`deleted`/`lock_updated`/`targets_updated`. Reapply is idempotent and never auto-syncs. `--write-rejects` (cannot combine with `--dry-run`) writes workspace-prefixed `.rej` candidates without touching managed files/member locks/targets/workspace.lock and reports `rejects[]`/`rejects_skipped[]`.
- `workspace promote-memory` is the explicit workspace memory sharing/promotion path (ADR-0041); plan-only by default, `--write` applies via guarded transactional writes to only the target member's `.agents/memorys/<name>`. `--from`/`--to` must be distinct valid members; `--files` requires simple `.md` basenames (stems get `.md`); source files must be real, non-symlink, non-empty UTF-8 files. `--mode merge` (default) creates missing targets; leaves identical/contained source text unchanged (idempotent); otherwise appends source with blank-line separation. `--mode copy` creates/keeps identical targets and overwrites differing targets only with `--force`; otherwise conflicts. Any conflict blocks all writes (exit 1); config/validation/arguments/source/guard/forbidden errors exit 2. JSON: `repo`, `from`, `to`, `mode`, `force`, `write`, `ok`, `applied`, `files[]` (action create/update/unchanged/conflict), `counts`, `conflicts[]`, `diff`, `would_write[]`, `written[]`. `--diff` prints unified diffs for planned changes.
- Explicit multi-level manifest: `<root>/.agents/workspace.json` schema 1 with a single root member (`path: "."`, `parent: null`, `inherit: []`) and child/grandchild members `{id, path, parent, inherit}`; `inherit` is an explicit subset of `mcp,rules,skills,agents,teams` (default none, propagated edge-by-edge).
- Validation enforces unique ids/paths, workspace-contained paths, existing member `.agents/` (targets/mcp optional for source nodes), parent links reaching the root, no cycles, depth <= 16, and same-depth aggregate conflicts; failures are fail-closed (`validate`/`check` exit 1, `sync` exit 2 without writes).
- `workspace list` shows members, inheritance, resolved surface origins and read-only ancestor memory excerpts (`--node` filters); `workspace check` runs per-member skills/rules/memory gates plus root generated-layer adapter/MCP drift, non-root member lock/pack and pack-declaration checks (workspace-prefixed paths), and optional `.agents/workspace.lock` validation (`WORKSPACE_LOCK_INVALID`/`WORKSPACE_LOCK_STALE`/`WORKSPACE_LOCK_DRIFT`; `--node` scopes member diagnostics).
- `workspace sync` aggregates all member rules/skills/agents/teams (deeper/more-specific member wins; equal-depth differing content is `WORKSPACE_CONFLICT`) and MCP (non-root merged in depth order, root `.agents/mcp.json` applied last as highest host override) into the root shell's generated layer; child `.agents/` and child host layers are never written. Symlink delivery is rejected for aggregated sources.
- Memory stays local-writable per node; ancestor memory is shown read-only in JSON summaries and never automatically copied/merged; explicit sharing/promotion uses `workspace promote-memory` with plan-by-default/`--write` and conflict fail-closed semantics. Existing single-project `sync`/`check` do not auto-detect the manifest.

## sync

```text
agents-kit sync [--dry-run] [--prune] [--diff] [--worktrees] [--force] [--launchers]
                [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
```

- Requires an initialized repo (`.agents/targets.json` and effective `.agents/mcp.json`); otherwise exits 2.
- `--launchers` additionally materializes the kit-managed MCP launcher files (`scripts/agents/mcp-launch.py`/`.sh`/`.cmd`) from embedded templates into an already-initialized repo without running `init`; `--dry-run`/`--diff` preview it. Existing kit-generated launchers are updated; an existing non-kit file (for example a host-custom launcher) causes a fail-closed collision error (exit 2) with zero writes so host launchers must be retired/moved first. Plain `sync` remains launcher-neutral.
- Renders the Generated Layer for all enabled hosts:
  - `.mcp.json` with top-level `$comment` and `mcpServers`; OpenCode output defaults to V2 `mcp.servers` for new/no-config projects, preserves existing V1 when `mcp_format: auto`, honors explicit `mcp_format: v1|v2`, preserves non-`mcp` keys/style and host-owned `instructions[]`, reads JSONC comments/trailing commas, and fails closed when rewriting a `.jsonc` target containing comments/trailing commas. Unmanaged existing MCP names (`.mcp.json`/OpenCode) fail closed exit 2 with import/`--force` guidance; `--force` explicitly overwrites them.
  - OpenCode agents: `.agents/agents/*.md` → `.opencode/agents/*.md` in v2 native frontmatter (`permissions` array for read-only roles; `model: inherit` omitted; no v1 `permission`/`tools` passthrough); skills stay native under `.agents/skills` (no copy). Optional `role_fields.policy` controls dropped source-field diagnostics/preservation (`ROLE_FIELD_DROPPED`; `warn` default/`preserve`/`strict`/`off`). Optional `skill_lint` strict profile adds frontmatter/reference/path and trigger-matrix checks (ADR-0053).
  - CodeBuddy: `.agents/rules/**/*.md` → `.codebuddy/rules/**/*.md` (with `description`/`alwaysApply` and block-list `paths:` frontmatter), skills copied to `.codebuddy/skills/<name>/` (with `.agents-kit-generated` marker), agents rendered to `.codebuddy/agents/`.
  - Qoder: rules copied to `.qoder/rules/`, skills copied to `.qoder/skills/<name>/`, agents rendered to `.qoder/agents/`.
  - Root AGENTS `agents-skills`/`agents-memory`/`agents-mcp` marker regions are rendered deterministically from `.agents/` and drift-checked (`DRIFT_MARKER_CONTENT`); content outside markers is preserved. Optional `root_docs` config can rename/opt out markers, compact skills/digests, or set `max_bytes` (`ROOT_DOC_BUDGET_EXCEEDED`). Optional `repo_templates` config renders template-driven repository documents and marker data sources (`lines`/`skills`/`decisions`) with `TEMPLATE_DOC_DRIFT`/`TEMPLATE_DOC_MISSING`/`TEMPLATE_DOC_INVALID`. Optional `inventory_lint`/`quota_lint` add hand-maintained doc inventory and quota-cap checks (`INVENTORY_*`/`QUOTA_*`). Optional `budget_lint` enforces resident-context/document byte budgets and renders the generated budget inventory (`BUDGET_*`). Optional `rule_lint` strict profile adds citation/path and mounted-rule/MCP-router checks (ADR-0054). Optional `governance_lint` adds role/team structural and generated-tracked checks (ADR-0055); copyable gate/evidence patterns live in `templates/governance-patterns.md`.
  - Host paths and `delivery` (`native|copy|symlink`) are configurable in `targets.json` (`agents_source`/`agents_target`, `skills_source`/`skills_target`, `rules_source`/`rules_target` or `constraints_target`); defaults: OpenCode skills native, other assets copy. Config types are strict; symlink delivery is explicit opt-in and rejected for agents and rule frontmatter conversion.
  - Read-only roles (`read_only: true`) are downgraded: OpenCode emits v2 `permissions` (`edit`/`shell` deny), CodeBuddy/Qoder strip write/exec tools and add `permission` deny fields (`edit`/`write`/`shell`/`bash`). Generated cards/rules carry the stable header after frontmatter (or at top) and never embed the kit version; binary/executable skill assets are preserved.
  - Source trees containing symlinks are rejected (never followed/copied). Unsupported surfaces/deliveries produce warnings (`ADAPTER_SURFACE_UNSUPPORTED`, `ADAPTER_DELIVERY_UNSUPPORTED`); missing literal OpenCode `instructions[]` entries produce `ADAPTER_INSTRUCTIONS_MISSING`; unknown enabled host kinds produce `ADAPTER_UNKNOWN_HOST`; stale kit-generated host outputs (header-marked files, marker-owned copied skill dirs, `.agents`-targeted managed links) produce `ADAPTER_STALE` in `check` and are removed only with `--prune`; unmarked host-only skills/foreign symlinks are preserved.
- Disabled MCP entries are omitted; output is deterministic and idempotent; two consecutive syncs are byte-identical.
- Built-ins dispatch via the platform launcher wrapper unless an explicit `command` override is configured (then the resolved command is rendered directly). POSIX renders `scripts/agents/mcp-launch.sh <name>`; Windows renders `cmd /c scripts\agents\mcp-launch.cmd <name>`; both call the shared `scripts/agents/mcp-launch.py` core. Custom stdio/remote entries render directly.
- `--dry-run` computes the plan without writing; `--diff` prints a unified diff. Both can be combined.
- P-mode flags (resolved relative to `--repo`):
  - `--source PATH`: canonical source directory (e.g. submodule `.agents`); MCP project config is `<source>/mcp.json`.
  - `--target-root PATH`: generated layer root (default `--repo`).
  - `--targets PATH`: targets config path override.
  - When `--source` differs from `<target-root>/.agents`, parent `.agents/mcp.json` overrides project config per field (`env` merges per key). Adapter sources resolve relative to `--source` and outputs relative to `--target-root`, leaving submodule `.agents/` untouched.
- Guard: pre-validates all targets before writing; refuses canonical `.agents/` writes, path traversal, symlinked targets/parents, and `forbidden_paths`; exit 2 on refusal.
- `--worktrees` resolves the linked Git worktrees (project subdirectory mapping preserved) and runs sync sequentially in each, printing a `worktree:` header per result; exit 2 when the repository/worktree list is unreadable. `--prune` preflights stale paths with guards/`forbidden_paths` and removes them after the main transaction commits (guarded best-effort cleanup). `--force` allows overwriting unmanaged existing MCP entries; without it sync fails closed and suggests `adopt --from-mcp/--from-opencode --write`.

## check

```text
agents-kit check [--staged] [--worktrees] [--nested] [--json]
                 [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
```

- Strictly read-only; requires `.agents/targets.json` (or `--targets`) and exits 2 on uninitialized repo or invalid JSON/unsupported schema.
- Runs `mcp`, `skills`, `rules`, `memory` and `drift` gates; `--nested` additionally runs the read-only nested-project report (warnings only). `--staged` validates a temporary export of the Git index snapshot without touching the working tree (read-only git export; exit 2 outside Git or on an unreadable index; `--source`/`--target-root`/`--targets` must be repo-relative and stay inside the snapshot; JSON adds `"staged": true` and maps resulting paths back to `--repo`). `--worktrees` validates every registered Git worktree (project subdirectory mapping preserved), returns `worktrees[]` per-worktree results and top-level flattened `findings` carrying `worktree`; it cannot be combined with `--staged` (exit 2) and exits 2 outside Git or on an unreadable worktree list.
- Validates: `.agents/mcp.json` schema/fields (legacy schema 1 emits a warning), built-in/custom selection validity, enabled launcher existence, `local-mcap` has provider or explicit command, generated `.mcp.json` and opencode `mcp` match selection, no disabled residue, no `.agents/mcp.local.json`/secret-like leakage into generated files, and adapter output/link drift (`ADAPTER_GENERATED_MISSING`, `ADAPTER_DRIFT`, `ADAPTER_CONFIG_INVALID`, plus `ADAPTER_SURFACE_UNSUPPORTED`/`ADAPTER_UNKNOWN_HOST` warnings). The drift gate also reports a pending/invalid durable transaction journal (`TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`) without restoring anything.
- Human output prints `check: ok` (zh: `check：通过`) or finding lines; `--json` prints structured findings.
- Exit `0` clean or warnings only; `1` error findings; `2` usage/config/guard error.

Finding codes:

| Code | Severity | Meaning |
|---|---|---|
| `MCP_CONFIG_MISSING` | error | `.agents/mcp.json` missing |
| `MCP_LEGACY_SCHEMA` | warning | schema 1 `mcpServers`; run `adopt --write` |
| `MCP_UNKNOWN_SERVER` | error | unknown entry without command/url or invalid custom server |
| `MCP_PROVIDER_MISSING` | error | `local-mcap` enabled without provider implementation or explicit `command` |
| `MCP_LAUNCHER_MISSING` | error | enabled launcher-backed server but launcher file missing |
| `MCP_GENERATED_MISSING` | error | `.mcp.json` or `.opencode/opencode.json` missing |
| `MCP_DRIFT` | error | generated MCP block differs from selection (run `sync`) or generated JSON invalid |
| `MCP_DISABLED_RESIDUE` | error | disabled server still present in generated layer |
| `MCP_LOCAL_SECRET_LEAK` | error | generated file contains local override value/reference or secret-like env value |
| `ADAPTER_GENERATED_MISSING` | error | expected adapter output file/link is missing; run `sync` |
| `ADAPTER_DRIFT` | error | adapter output content/link differs from plan; run `sync` |
| `ADAPTER_CONFIG_INVALID` | error | host path escapes target root or `delivery` mode is invalid/unsupported |
| `ADAPTER_SURFACE_UNSUPPORTED` | warning | declared host surface is not implemented; skipped |
| `ADAPTER_UNKNOWN_HOST` | warning | enabled host kind unknown; skipped |
| `TRANSACTION_JOURNAL_PENDING` | error | active or leftover committed transaction journal under `.cache/agents-kit/transaction/`; inspect/restore with `recover` then `recover --write` |
| `TRANSACTION_JOURNAL_INVALID` | error | corrupt/unsafe transaction journal manifest, path or backup; inspect/fix before recovery (`recover` exits 2 fail-closed) |

## status

```text
agents-kit status [--json] [--repo PATH]
```

- Read-only project summary. Human lines: tool/version/source, repo, initialized, hosts on/off, MCP enabled count/names (or `not configured` when no MCP config exists), memory backend/MCP availability, lock version, and `errors: ...` when configuration/lock errors exist.
- `--json` keys include `tool` (`name/version/source/path/dirty`), `repo`, `initialized`, `config` (`schema/kit_version/source/locale/packs/hosts/forbidden_paths/memory/root_docs/role_fields/memory_lint/skill_lint/rule_lint/governance_lint`), `config_path`/`legacy_targets_path` when initialized, `memory` (`backend`, `configured`, `mcp_enabled`, `mcp_server`, `digest`, `workspace`, `command`, `available`, `install_hint`, `description`, plus backend-specific `script`/`script_present`/`note`), `mcp` (`config_path`, `config_present`, `schema`, `legacy_schema`, `migration_needed`, `launcher`, `total`, `enabled`, `disabled`, `custom`, `generated`), `lock` (`schema`, `kit_version`, `artifact`, `sha256`, `file_count`, `packs_selected`, `packs_file_count`, `packs_overridden`, `packs_health`: `{total, clean, stale[], modified[], missing[], overridden[], override_source_updated[], source_unavailable[]}`) and `errors`. Uninitialized projects still return exit 0 with `initialized: false`. `packs_health` is read-only: `stale` means an unmodified managed file older than current pack source, `modified` an unrecorded local edit, `overridden` all recorded overrides, `override_source_updated` the subset whose upstream changed, and `source_unavailable` non-overridden files whose pack source cannot be resolved.

## mcp

```text
agents-kit mcp list    [--json] [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
agents-kit mcp status  [--json] [--source PATH] [--target-root PATH] [--targets PATH] [--repo PATH]
agents-kit mcp usage   [--since 7d] [--now ISO8601] [--server NAME]... [--all-projects]
                       [--db PATH] [--json] [--watch] [--interval 5..86400]
                       [--source PATH] [--target-root PATH] [--targets PATH]
                       [--lang en|zh-CN] [--repo PATH]
agents-kit mcp pins    [--pins PATH] [--repo PATH]
agents-kit mcp setup   [--force] [--pins PATH] [--repo PATH]
agents-kit mcp sync    [--force] [--pins PATH] [--repo PATH]
agents-kit mcp index   [--pins PATH] [--repo PATH]
agents-kit mcp enable  <name> [--repo PATH]
agents-kit mcp disable <name> [--repo PATH]
```

- `mcp list`: shows built-in catalog servers + custom entries, selection, source (`default`/`project`/`parent`/`custom`/`legacy`), requires, dependency availability and resolved command. Works even before `.agents/mcp.json` exists (catalog defaults shown). `--json` returns `repo`, `catalog_schema`, `config_path`, `config_present`, `legacy_schema`, `launcher`, `servers[]` (name/builtin/kind/enabled/default_enabled/source/type/requires/dependencies/available/explicit_command/command/url/version/provider/env_keys/valid/error).
- `mcp status [--json] [--pins PATH]`: adds initialized flag, config summary, generated-layer existence/consistency for `.mcp.json` and `.opencode/opencode.json`, `findings`, `consistent`/`ok`. When the host pin registry exists at the default `scripts/agents/mcp-servers.json` (or explicit `--pins`) the response also includes `pins` (`registry`, `toolchain {npm,pixi}`, per-server pin/resolution/browser or pixi env state, and canonical `.agents/mcp.json` enabled names); human output prints `[mcp] registry/toolchain/<server>/canonical` lines. Missing default registry omits `pins`; missing explicit `--pins` exits 2. `--json` exposes the full structure; human output prints server lines, generated status and findings.
- `mcp pins`: read-only verbatim print of the host-owned pin registry (`--pins PATH`, default `<repo>/scripts/agents/mcp-servers.json`); missing registry exits 1. Registry schema is a flat JSON object mapping server names to pinned specs: `kind` (`npm` requiring `pkg`/`bin`/exact `version`, or `pixi` requiring `pixi_env`/`task`/exact `version`), optional `args`, `browser`, `probe_mode`, `headless`, `probe`, `index_task`, `description`; unknown fields, `latest`/empty versions, malformed types and non-token values (whitespace, control characters or leading `-` in server names/`pkg`/`bin`/`version`/`pixi_env`/`task`) fail closed (exit 2).
- `mcp setup [--force]` / `mcp sync [--force]` (alias): explicit write/network provisioning commands for the pinned registry. npm servers install only into the project-local prefix `<repo>/.cache/agents-kit/mcp/npm` (never `-g`); pixi servers install their `pixi_env` from the repo manifest; pinned Playwright browsers install via the local Playwright CLI. Child processes receive a minimal allowlisted environment (PATH/HOME/TMPDIR/locale/XDG/pixi/Playwright-platform/Windows system vars only; ambient secrets are dropped and `npm install` gets an explicit `--` before the package spec). Install state is JSON schema 1 `{"schema":1,"servers":{"<name>":{"kind":"npm","pkg":...,"version":...,"bin":...}}}` written atomically under the git-ignored cache at `<repo>/.cache/agents-kit/mcp/install-state.json`; corrupt state is ignored and reprovisioned. Already-pinned servers are present/idempotent; `--force` reinstalls; a missing toolchain is a visible SKIP (exit 3), including mixed runs with some servers ready, and failures exit non-zero. Only these explicit commands may touch the network; `list`/`status`/`usage`/`pins`/`check`/`sync` never invoke npm/pixi or provision implicitly.
- `mcp index`: builds the project codegraph index using the pinned local `codegraph` binary (falling back to `PATH`); runs `codegraph init` only when `<repo>/.codegraph` is absent, then `codegraph index`; missing binary is a visible SKIP (exit 3).
- Host exposure: the CLI surface is `list`, `status`, `usage`, `pins`, `setup`, `sync`, `index`, `enable`, `disable`; `enable`/`disable` are writes limited to `.agents/mcp.json` (follow with `sync`), while `setup`/`sync`/`index` are explicit provisioning/build writes. `probe` and `launch` are helper protocols/gates, not `mcp` CLI actions. The offline probe helper is a module CLI (`python3 -m agents_kit.mcp.probe --repo PATH [--memory-policy FILE] [--probe-mode --probe-root DIR] [server]`; exit 0/3/1/2 same success/SKIP/fail/usage semantics), not an `mcp` action.
- `mcp enable <name>` / `mcp disable <name>`: modify **only** `<repo>/.agents/mcp.json`; never touch generated files. Works for built-ins (added explicitly if omitted) and custom entries already declared in the file. Unknown name, uninitialized repo (missing targets or mcp config), or legacy schema 1 exits 2. On success prints `sync`/`check` next steps.
- Schema 1 cannot be edited directly by `enable`/`disable`; run `adopt --write` first.
- `mcp usage`: read-only usage view from the `sync`-materialized report cache. Default window is `7d`; `--now` is one-shot only. It validates only `<target_root>/.cache/agents-kit/tools/mcp-usage-report.py` (no symlink components, canonical containment, `O_NOFOLLOW` fd hash against immutable bundled template bytes ignoring `AGENTS_KIT_ASSETS`, verified copy in a private 0700 temp dir), executes the report as an isolated subprocess (`-I`, `shell=False`, exact env allowlist, stdout 16 MiB cap, stderr discarded) with the resolved `--repo`, `--target-root`, mapped `--source-dir`/`--targets`, `--db`, `--lang`, and `--server` values; P-mode and relative paths resolve against the resolved repo. Missing/tampered/stamp-escape failures exit 2 with sync hint. `--json` one-shot returns schema-1 JSON/error envelopes (argparse/validation failures too; human errors are localized EN/zh-CN). `--watch` requires POSIX TTY with usable `TERM`, rejects non-empty `CI` and `--json`/`--now`, uses in-place ANSI clear + cursor hide/restore, `STALE` last-frame retention for transient report codes, fatal/unknown/protocol errors exit 2, Ctrl-C exits 130, SIGTERM 143, SIGHUP 129, and interval is sleep-after-completion. Windows watch fails with `USAGE_WATCH_UNSUPPORTED_PLATFORM`; Windows one-shot remains supported. Effective timeout is `AGENTS_KIT_MCP_REPORT_TIMEOUT_SECONDS` (default 60s) + 15s hard grace; invalid timeout fails before spawn.
- `mcp usage -h` and other help surfaces use a raw-argv `-h/--help` pre-scan (works with invalid/mutually-exclusive flags, non-TTY, missing cache/TERM). `--lang` is strictly `en|zh-CN` for this command; unknown values exit 2 `USAGE_INVALID`. Report error/warning code sets are source-synced (`ReportError` AST extraction; warning codes include `AMBIGUOUS_TOOL_NAME`); unknown errors fatal, unknown warnings pass through.

## doctor

```text
agents-kit doctor [--json] [--repo PATH]
```

- Read-only checks: `python>=3.8`, `repo_exists`, `git_repo`, `targets_present`, `targets_valid`, `kit_lock_present`, `lock_valid`, `mcp_config_valid`, `dev_override`, `forbid_dev`, plus optional tool availability `node`, `pixi`, `chromium`, `provider` (looks for `scripts/agents/mcp-mcap.py` / MediaServo path), `mcp_fetch` mode and optional `memory` backend availability/install hint/script presence (`note` for advanced ReMe). Never installs or downloads anything.
- `targets_present` and absence of `kit.lock`/`.agents/mcp.json` are informational/optional; an existing but invalid targets config, `kit.lock` or `.agents/mcp.json` fails its non-optional `targets_valid`/`lock_valid`/`mcp_config_valid` check (memory is reported as not checked). Top-level `ok` ignores `targets_present` and optional checks; each check has `ok` and `detail`. Exit 0 (diagnostic; missing optional tools or absent optional configs are reported as `WARN`, not a failure).

## upgrade

```text
agents-kit upgrade [--to VERSION] [--dry-run] [--write-rejects] [--json] [--repo PATH]
```

- `--dry-run` is a read-only plan and works in dev mode (`dev_mode: true`). Plain `upgrade` is strict fail-closed apply: if any conflict/unavailable pack exists it exits 1 and writes nothing (including no `.rej`). `--write-rejects` is the explicit opt-in mode that writes only `<path>.rej` upstream candidates for conflicts with target content; it never changes managed files, `targets.json` or `kit.lock`.
- Apply and `--write-rejects` require a released non-dev kit artifact; dev mode exits 2. `--write-rejects` cannot be combined with `--dry-run`.
- `--to VERSION` is optional (default: running kit version) and must match the running kit artifact's base version because target content comes from its embedded assets; no network fetch/download occurs. Invalid version exits 2; mismatch exits 2 naming the running version. Requires initialized `.agents/targets.json` and `.agents/kit.lock`; missing/invalid configs or lock exit 2.
- Plan compares `lock.packs.files` baselines, current local files and target pack files for selected packs with actions `unchanged`, `create`, `update`, `delete`, `preserve_override`, `conflict` (recorded overrides are preserved; local/upstream divergence, missing files, untracked differing files, symlink/directory/escape targets, unavailable packs and ownership/collision conflicts fail closed as conflicts).
- Existing generic `lock.files` entries are mapped to deterministic running-kit template targets (`.agents/mcp.local.json.example`, `.githooks/pre-commit`, `scripts/agents/mcp-launch.py`/`.sh`/`.cmd`) with actions `unchanged`/`update`/`conflict` and `source: "template"`: local == target is unchanged; local == baseline with a differing target updates; local edits with unchanged upstream are kept as unchanged; unknown paths, missing/unsafe local files, local+upstream divergence and pack-ledger collisions fail closed as conflicts. `packs install` populates `lock.files` for matching known template outputs; `init` still does not write `kit.lock`.
- Clean apply preflights every guard, snapshots originals into the durable repo-local journal under `.cache/agents-kit/transaction/` (fsynced backups + active manifest before the first mutation), writes/updates created/updated pack and mapped template files atomically (preserving executable/template modes), deletes only baseline-matching regular files, preserves overrides and refreshes their ledger baselines, updates pack ledger records, mapped `lock.files` baselines and `kit.lock`/`targets.json` `kit_version` when needed, and never auto-`sync`. Writes and deletes share one durable transaction: any caught IO/guard/interrupt failure rolls back replaced/created/deleted files, symlinks, modes and new empty directories in reverse order (no-op when content already matches); incomplete rollback reports a combined error (exit 2) and keeps the journal for recovery. Process death leaves an active journal; `check` reports it and `recover`/`recover --write` inspect/restore or clean up (ADR-0043). Validation/conflict failures leave nothing written; guard errors exit 2.
- Reject-candidate writes are also transactional/rolled back on mid-write failure. Human output differs by mode (plan/apply/rejects); mapped template plan actions are tagged `[template]` (localized). `--json` returns the plan keys plus: apply adds `mode: "apply"`, `dry_run: false`, `applied`, `written`, `deleted`, `lock_updated`, `targets_updated`; rejects adds `mode: "write-rejects"`, `dry_run: false`, `applied: false`, `rejects[]` (`path`/`reject_path`), `rejects_skipped[]`, `written[]` and covers both pack and mapped template conflicts with target content.
- Exit codes: dry-run `0` clean / `1` conflicts or unavailable packs; apply `0` applied (including no-op) / `1` blocked; write-rejects `0` successful operation (inspect `rejects`/`conflicts` for remaining conflicts); `2` usage/config/version/lock/guard errors. After apply (or after resolving rejects) run `sync` then `check`.

## recover

```text
agents-kit recover [--write] [--json] [--repo PATH]
```

- Inspects or recovers an interrupted durable transaction journal at `.cache/agents-kit/transaction/` (ADR-0043). Read-only plan by default; `--write` restores active entries and clears the journal. Works on any existing repo directory and never runs implicitly from `check`/`sync`/`upgrade`.
- The journal is `journal.json` (schema 1: `transaction_id`, `state: active|committed`, ordered `entries[]` with `path`/`kind` and file `backup`/`mode`/`sha256`/`size` or symlink `link`, plus `created_dirs[]`) and `backup-N.bin`. `recover` validates schema, safe repo-relative paths (rejects absolute/traversal/drive/colon/escape/journal collisions), non-symlink journal ancestors, and active backup sizes/SHA-256 before restoring.
- Plan JSON: `schema`, `repo`, `journal_path`, `present`, `write`, `ok`, `transaction_id`, `state`, `entries[]` (`path`, `kind`, `action: restore|remove|cleanup`), `created_dirs[]`, `would_restore[]`, `would_remove_dirs[]`, `restored[]`, `removed_dirs[]`, `cleaned`, `orphan_cleaned`, `would_clean_orphan`; committed journals also expose `would_cleanup`. `--write` restores active entries in reverse order, removes empty created dirs and clears the journal (`restored[]`, `removed_dirs[]`, `cleaned: true`). Committed journals only clean up (`cleaned: true`, no file restore). A journal directory without manifest is reported as orphan, blocks new write transactions until cleaned, and is removed only with `--write` (`orphan_cleaned: true`). Corrupt manifests, unsafe paths (including VCS metadata such as `.git/**` and project `forbidden_paths`), missing/symlink backups or hash/size mismatches exit 2 and leave files + journal untouched. Recovery is idempotent; a leftover journal blocks new write transactions (exit 2 with `recover --write` hint).
- `check` (drift gate) and `workspace check` report `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID` read-only; `check` exit 1 on these findings.

## dev

```text
agents-kit dev install-cache [artifact] [--allow-unverified]
```

- Developer-only helper namespace. `install-cache <artifact>` validates `agents-kit-<version>.pyz` + required sibling `SHA256SUMS` (unless `--allow-unverified`), copies it atomically to `AGENTS_KIT_CACHE` (default `~/.cache/agents-kit/<version>/`) and is idempotent. `scripts/build_release.py` / `scripts/dev.py` remain usable developer scripts; see also `scripts/verify.sh|.cmd` and `scripts/build-release.sh|.cmd`.

## JSON Output and Findings

- `--json` is supported on `check`, `status`, `doctor`, `recover`, `upgrade` (dry-run/apply/rejects), `workspace` actions, `packs` list/info, `mcp list`, and `mcp status`. JSON keys/identifiers remain stable English across locales; output is indented and sorted by key.
- `check --json` shape: `repo`, `target_root`, `targets_path`, `legacy_targets`, `findings[]` (`code`, `severity`, `path`, `message`), `gates: {"mcp": [...], "skills": [...], "rules": [...], "memory": [...], "drift": [...]}` (plus `nested` when `--nested`), `errors`, `warnings`, `ok`. Exit status still follows findings (`1` on errors).
- `check` warnings (`MCP_LEGACY_SCHEMA`) do not fail the command; errors do.
- Canonical JSON contract: in every `--json` response, `errors` and `warnings` are integer counts (not lists); details live in `findings[]` (`code`/`severity`/`path`/`message`) or `error_messages[]` / `warning_findings[]` where present. `status --json` exposes `errors`, `warnings`, and `error_messages[]`; `workspace sync --json` exposes `warnings` (count) plus `warning_findings[]`. An exit-2 fatal JSON envelope is `{"ok": false, "error": "<message>", "errors": 1, "warnings": 0, "error_messages": ["<message>"], "findings": []}`. Contract fixtures live in `tests/fixtures/json_contracts/` and are enforced by `tests/test_json_contracts.py`.

---
