# 04 · Architecture

English | [简体中文](zh-CN/04-architecture.md)

## Layers

```text
CLI layer        agents-kit arg parsing, --repo/--kit-bin/--lang/--json/--dry-run/diff, exit codes
   │
Service layer    init / adopt / sync / check / status / doctor / mcp (list/status/enable/disable)
   │
Domain layer     ProjectConfig(targets) / SourceTree(.agents) / LockFile / MCP catalog+selection
                 RenderPlan / PlannedFile / Finding / KitInfo
   │
Adapter layer    Adapter: opencode / project_mcp / codebuddy / qoder (implemented); claude/cursor/codex disabled
Gate layer       Gate: drift / skills / rules / memory / mcp / nested
   │
Infrastructure   filesystem guard, git wrapper, json/toml io, cache/artifact resolver, dev runner, i18n
```

`--repo` semantics: target project root (default cwd; absolute/relative; must be a directory; accepted before/after subcommands). It is distinct from `--source/--target-root/--targets` (P-mode path overrides for `sync`/`check`) and `AGENTS_KIT_DEV` (kit implementation override). Both locales explain this in `-h`.

## Source Layout

```text
AgentsKit/
  PROTOCOL.md  MANUAL.md  README.md  AGENTS.md  CONSTRAINTS.md  CHANGELOG.md
  README.zh-CN.md  PROTOCOL.zh-CN.md  MANUAL.zh-CN.md  AGENTS.zh-CN.md  CONSTRAINTS.zh-CN.md
  pyproject.toml  setup.py  .python-version
  agents_kit/
    __init__.py          version and package metadata
    __main__.py          python -m agents_kit
    cli/
      __init__.py        public main/build_parser facade
      parser.py          command and argparse construction
      emit.py            human-readable output emitters
      dispatch.py        command dispatch and JSON/fatal envelopes
    i18n.py              locale catalog (en default, zh-CN) and locale resolution
    runner.py            dev/cache/installed resolution and override guardrails
    model.py             dataclass domain models
    layout.py            resolved PathContext dataclass and path containment helpers
    fsutil.py            shared sha256 and tolerant byte-read helpers
    config.py            targets.json / kit.lock loading and validation
    pack_catalog.py      read-only pack catalog/source resolution and pack health
    frontmatter.py       YAML-subset frontmatter parser for skills/roles/teams/rules
    desired.py           shared DesiredState builder/apply helper for single and workspace sync
    mcp/
      __init__.py        facade re-exporting the public MCP API
      constants.py catalog.py config.py resolve.py render.py launcher.py migrate.py
    resources.py         asset resolution: AGENTS_KIT_ASSETS -> package _assets -> checkout
    memory.py            optional memory backend selection/derivation (no engine; MCP entry, tiny router, cache assets)
    render_docs.py       deterministic root AGENTS marker rendering (skills index + memory router/digest + agents-mcp router)
    kit_templates.py      deterministic kit-managed template targets for lock.files/upgrade
    workspace.py         explicit workspace manifest validation, aggregation and memory summaries
    plan.py              RenderPlan computation and guarded writes
    transaction.py       durable write-ahead transaction journal, reverse rollback and crash recovery
    guard.py             path/symlink/forbidden_paths guard
    gitutil.py           read-only git wrappers (is_git_repo/head_sha/worktrees/index_snapshot/worktree_project_roots)
    adapters/
      base.py            Adapter abstraction and capability set
      common.py          shared adapter planning (paths, delivery, role downgrade, rules/skills/agents)
      render.py          collect adapter plans + warnings for sync/check
      opencode.py        OpenCode adapter (native skills, rendered agents)
      project_mcp.py     project MCP capability marker
      codebuddy.py       CodeBuddy adapter (rules .md + paths:, skills, agents)
      qoder.py           Qoder adapter (rules, skills, agents)
    gates/
      base.py            Finding/Gate base
      drift.py skills.py rules.py memory.py mcp.py nested.py
    services/
      init.py adopt.py sync.py check.py status.py doctor.py mcp.py cache.py stub.py
      packs/
        __init__.py lock.py install.py
      workspace/
        __init__.py common.py check.py sync.py bootstrap.py upgrade.py memory.py
  packs/                              thin catalog/distribution metadata (no duplicated content)
    targets/default.json
    mcp/servers.json      schema 2 built-in MCP catalog (4 pinned servers)
    memorys/*.md                      status/conventions/decisions/pitfalls/backlog templates
    index.json profiles/ optional/    machine catalog, selection profiles, optional namespace
    rules|skills|agents|teams/README.md  catalog/layering docs
    EVALUATION.md README.md NOTICE.md evaluation guidance, catalog, provenance
  templates/
    AGENTS.md.tmpl     legacy minimal root AGENTS.md template (sync/init --with-root-docs share render_minimal_root_doc)
    agents-kit.shim.tmpl  agents-kit.shim.cmd.tmpl   POSIX / Windows shim templates
    mcp-launch.py.tmpl    cross-platform MCP launcher core (catalog embedded at init)
    mcp-launch.sh.tmpl  mcp-launch.cmd.tmpl   POSIX / Windows launcher wrappers
    memory-cache.py.tmpl  optional standalone FTS5 sidecar (materialized by sync for sqlite-fts5 backend)
  .agents/                Single authoring source + repository governance tree; `.agents/ecosystem-sources.json` is the external scan watchlist (targets, mcp, project rules under rules/agentskit/, all built-in rules/skills/agents/teams content, local maintainer role, memorys). Logical packs/{rules,skills,agents,teams}/... resolve here in checkout; release builds assemble complete logical packs/ assets from here + thin packs metadata/templates (ADR-0029).
  .githooks/              commit-msg (commit-lint) and pre-commit local gates
  .commitlint.json        Commit-lint policy
  tests/
    test_cli.py test_model_guard.py test_mcp.py test_commit_lint.py test_presets.py test_governance_gates.py test_packaging.py test_packs_adapters.py test_workspace.py test_transaction_journal.py test_frontmatter.py test_memory_cache.py test_memory_integration.py test_ecosystem_scan.py test_boundaries.py test_json_contracts.py test_desired_parity.py test_security_hardening.py test_mcp_migration.py test_release_notes.py
  scripts/
    agents-kit(.sh)  agents-kit.cmd  verify.sh|.cmd  build-release.sh|.cmd
    build_release.py  release_notes.py  run_tests.py  dev.py  commit-lint.py  install-hooks.sh|.cmd  check-doc-links.py
    ecosystem_scan.py  ecosystem-scan.sh|.cmd   deterministic stdlib external-repo scan tooling (thin entrypoint + wrappers; report only; no fetched-code execution)
    ecosystem_scanner/                        stdlib scan modules: constants/common/scanner/report/cli
    agents/memory-cache.py            optional standalone FTS5 hot-cache sidecar (repo tooling; template asset materialized only for sqlite-fts5)
  docs/
    ... English docs
    zh-CN/ Chinese mirrors
    adr/
```

## Rendering Data Flow

```text
Load .agents/targets.json + kit.lock
        │
        ▼
Scan Canonical Source: rules/**、skills/*/SKILL.md、agents/*.md、memorys/*.md、mcp.json
        │
        ▼
For each enabled hosts[] call Adapter.plan(ctx)
        │
        ▼
Merge into RenderPlan (PlannedFile list: path/content/source/policy)
        │
        ├─ check: compare with disk/index snapshot -> Finding[] -> exit 0/1
        ├─ sync:  guard check -> preflight rejects directory targets -> atomic writes -> skip unchanged / report written
        └─ diff:  print unified diff, no writes
```

Design points:

- `check` and `sync` share one RenderPlan so "check passes but sync writes something else" cannot happen.
- Single-project `sync` and `workspace sync` share the `desired.py` DesiredState builder/apply helper (`build_desired_state`/`apply_desired_state`); parity is enforced by `tests/test_desired_parity.py`.
- Adapters are pure: read context, return plan; never write, access network or run commands.
- Each generated file has a `policy` (`replace` / `markers` / `skip-if-exists`) handled centrally.
- Root docs replace only marker regions; other generated files are fully generated. Root skill markers group `tier: workflow` entry skills first, then specialist skills (ADR-0037; [11-workflow-layering.md](11-workflow-layering.md)).
- Paths resolve relative to `--repo`; P-mode overrides via `--source/--target-root/--targets`; explicit multi-workspace commands resolve `.agents/workspace.json` members, aggregate all member rules/skills/agents/teams (deeper wins, same-depth conflicts fail) and root MCP override, render only into the root generated layer, expose read-only ancestor memory summaries, snapshot member locks to root `.agents/workspace.lock` via plan-by-default `workspace lock`, validate member lock/pack drift in `workspace check`, atomically upgrade initialized members via `workspace upgrade` (shared transaction rollback, workspace-prefixed `.rej`), and provide plan-by-default/guarded `workspace promote-memory` for explicit memory copy/merge. Guarded multi-file writes use a durable repo-local write-ahead journal (`transaction.py` under `.cache/agents-kit/transaction/`): changed write/delete/ledger paths and created dirs are snapshotted and fsynced before mutation, caught failures roll back and remove the journal, successful commits mark it committed then clean up, and process death leaves an active journal that read-only-by-default `recover [--write]` validates/restores or cleans up; `drift` gate and `workspace check` report `TRANSACTION_JOURNAL_PENDING`/`TRANSACTION_JOURNAL_INVALID`.
- MCP resolution: catalog defaults < project `.agents/mcp.json` < parent P-mode override. `sync` renders `.mcp.json` (`mcpServers`) and `.opencode/opencode.json` `mcp` (preserving non-MCP keys and local/stdio style), never reading `.agents/mcp.local.json` (read at launcher runtime, and read-only by `check` for leak scanning; never echoed). Disabled entries are omitted; guarded writes pre-validate all targets before the first write.
- `check` runs the `mcp` gate: config validity/legacy warning, selected built-ins, launcher existence, generated-layer drift/disabled residue, `local-mcap` provider/command requirement and local secret leakage; the `drift` gate also compares root AGENTS markers (pairing + content), lock/pack ledger hashes, adapter outputs (OpenCode/CodeBuddy/Qoder files and symlink targets) and stale kit-generated outputs against the same pure adapter plans used by `sync`. `sync`/`workspace sync` render root AGENTS markers via `render_docs.py` and support `--prune` for stale generated host outputs. `packs install` lives in `services/packs/` (read-only catalog/health in `pack_catalog.py`), resolves `packs/index.json`/profiles (or declared `targets.json.packs` with `--declared`; content paths map strictly through index entries to `.agents/` in the authoring checkout and to assembled embedded `packs/` assets in releases, honoring `forbidden_paths`), validates destinations, expands workflow skill `requires` transitively into required specialist packs, enforces fail-closed conflict-safe lock bookkeeping and writes through the same `RenderPlan`/guard; `--adopt` records existing differing regular files as explicit `overridden: true` entries (pack baseline hash), `--dry-run --diff` also emits informational upstream-vs-override diffs, and shared `pack_health` classifies clean/stale/modified/missing/overridden/override_source_updated for `status --json.lock.packs_health`; the drift gate warns `PACK_DECLARATION_MISSING` when `targets.json.packs` declares ids absent from an existing `packs.selected` ledger, `PACK_SOURCE_UPDATED` when current pack sources differ from materialized copies or override baselines, and `PACK_SOURCE_UNAVAILABLE` when a managed file cannot resolve its pack source (ADR-0028/ADR-0029/ADR-0030).

## Errors and Exit Codes

- `Finding(severity=error)` → `check` exit 1.
- Unparseable config, unsupported schema, guard violation, blocked dev override → exit 2.
- Human-readable errors to stderr; `--json` fatal errors also emit a structured JSON error object on stdout.

## Runtime Environment

- Python 3.8+ standard library; runnable from repo root via `python3 -m agents_kit` or `./scripts/agents-kit`.
- No network dependency; artifact resolution reads local cache/repo files only.
- Never imports or executes project code (security and portability).

## Existing Implementation Reuse Map

| Existing implementation | Target in AgentsKit |
|---|---|
| `MediaServo/scripts/agents/cli.py` | Dual-context `--source/--target-root/--targets`, dual-mode rendering, guard semantics |
| `MediaServo/.agents/targets.json` | Basis for `hosts[]` schema |
| `ModuKit/scripts/agents/agents-render.py` | Role card rendering (opencode/codebuddy/qoder permission downgrade) |
| `ModuKit/scripts/agents/memory-aggregate.py` | Memory digest generation |
| `ModuKit/scripts/agents/skills-index.py` / `rules-lint.py` | Skill/rule validation |
| `OpenDIADS/scripts/agents/mcp-links.py` | `.agents/mcp.json` → `.mcp.json`/opencode rendering and drift checks |
| `OpenDIADS/scripts/agents/hubs-links.py` | AGENTS.md generated regions and SKILL/CONSTRAINTS generation |
| `MSRCS/scripts/mcp-cli.py`, `gate-mcp.py` | MCP pin/launcher/probe gates (later as needed) |
| `ms_rtc/.githooks/pre-commit` | `sync + check --staged` integration pattern |
