# 14 · Recipes and Troubleshooting

English | [简体中文](zh-CN/14-recipes-and-troubleshooting.md)

> Goal-oriented recipes and common failure fixes. Command/option lookup is in [12-cli-reference.md](12-cli-reference.md); configuration details are in [13-configuration-reference.md](13-configuration-reference.md).

### New Project Initialization

```bash
mkdir -p /path/to/new-project
cd /path/to/AgentsKit

python3 -m agents_kit --repo /path/to/new-project init --mcp
python3 -m agents_kit --repo /path/to/new-project sync
python3 -m agents_kit --repo /path/to/new-project check --json
```

For a specific MCP set and language metadata:

```bash
python3 -m agents_kit --repo /path/to/new-project init \
  --languages rust,cpp --hosts opencode,project --mcp local-codegraph,local-serena
```

### Adopting or Migrating an Existing Repo

```bash
# 1. Read-only detection (legacy targets path/schema and MCP schema 1/2)
python3 -m agents_kit --repo /path/to/existing adopt --check

# 2. Write migration when needed (canonical targets schema 3 + MCP schema 2)
python3 -m agents_kit --repo /path/to/existing adopt --write

# 3. Render MCP generated layer and validate
python3 -m agents_kit --repo /path/to/existing sync --dry-run --diff
python3 -m agents_kit --repo /path/to/existing sync
python3 -m agents_kit --repo /path/to/existing check --json
```

If status shows `mcp.legacy_schema: true` / `migration_needed: true`, the legacy file uses `mcpServers`; `adopt --write` converts it to schema 2 and keeps the explicit server set.

### Enabling / Disabling MCP Servers (including `local-mcap`)

```bash
python3 -m agents_kit --repo /path/to/project mcp list --json
python3 -m agents_kit --repo /path/to/project mcp disable local-playwright
python3 -m agents_kit --repo /path/to/project mcp enable local-serena
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project sync
python3 -m agents_kit --repo /path/to/project check --json
```

`local-mcap` requires a project-owned provider or an explicit command:

```bash
# Option A: provide the project-owned provider at a default candidate path
# e.g. scripts/agents/mcp-mcap.py or 3rdparty/MediaServo/scripts/agents/mcp-mcap.py

# Option B: point .agents/mcp.json at an existing provider path
# "local-mcap": {"enabled": true, "provider_path": "3rdparty/MediaServo/scripts/agents/mcp-mcap.py"}

# Option C: give an explicit command override (rendered directly, no launcher needed)
# "local-mcap": {"enabled": true, "command": "python3", "args": ["scripts/agents/mcp-mcap.py"]}

python3 -m agents_kit --repo /path/to/project mcp enable local-mcap
python3 -m agents_kit --repo /path/to/project sync
python3 -m agents_kit --repo /path/to/project check --json
```

Until provider/command exists, `check` exits 1 with `MCP_PROVIDER_MISSING`; after adding a provider, re-run `check` (no config change needed if using default path; otherwise update `.agents/mcp.json`). `enable` itself only edits `.agents/mcp.json` and succeeds; the finding appears on the next `check`.

```bash
# Launcher behavior examples (run from the target repo root)
./scripts/agents/mcp-launch.sh local-codegraph
./scripts/agents/mcp-launch.sh local-mcap
# Windows cmd/PowerShell: scripts\agents\mcp-launch.cmd local-codegraph
# Missing provider/command -> non-zero exit with a clear error
```

### Custom MCP Servers (stdio / remote, e.g. qt-docs)

Add entries under `servers` in `.agents/mcp.json`, then `sync` and `check`:

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {"enabled": false},
    "my-tools": {
      "enabled": true,
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "some-mcp-server@1.2.3", "--stdio"],
      "env": {"LOG_LEVEL": "info"}
    },
    "qt-docs": {
      "enabled": true,
      "type": "remote",
      "url": "https://qt-docs-mcp.qt.io/mcp"
    }
  }
}
```

Generated `.mcp.json` gets `my-tools` as `{type: "stdio", command: "npx", args: [...], env: {...}}` and `qt-docs` as `{type: "remote", url: "..."}`; opencode gets the equivalent `mcp` entries. Keep secrets out of tracked config: put local env values in `.agents/mcp.local.json` (launcher runtime) instead of tracked `env`; `check` flags secret-like env values in generated files.

### Daily Development, Pre-commit and CI

Current working read-only check (MCP gate), run from the AgentsKit checkout against a target project:

```bash
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project check --json
```

If you are already inside the target project with `PYTHONPATH` pointing at the checkout (or `agents-kit` installed), use `--repo .` instead:

```bash
PYTHONPATH=/path/to/AgentsKit python3 -m agents_kit --repo . check --json
```

- Exit 1 means findings (run `sync` for drift, fix config/provider for errors); exit 2 means invalid invocation/config/guard problem.
- `check` runs the MCP gate plus lightweight `skills`/`rules`/`memory`/`drift` gates (including root marker content, lock/pack ledger, adapter output drift/stale), and `--nested` runs the opt-in nested report; `--staged` validates the staged Git index snapshot without touching the worktree (exit 2 outside Git/invalid index); `--worktrees` validates/syncs all registered Git worktrees (per-worktree results; cannot combine `--staged` and `--worktrees`). `upgrade` supports dry-run, fail-closed apply with durable transaction journal/rollback on caught failures, and opt-in `--write-rejects` for packs and mapped `lock.files` template targets (non-dev required for writes; unknown `lock.files` paths fail closed; matching known templates are recorded by `packs install`); interrupted writes are inspected/restored with `agents-kit recover [--write]`; `claude`/`cursor`/`codex` adapters remain roadmap items.
- In CI, pin the AgentsKit checkout/commit and call it via `PYTHONPATH`/`scripts/agents-kit` (or a future pinned package); set `AGENTS_KIT_FORBID_DEV=1` if no dev overrides should be allowed. Never hand-edit generated `.mcp.json`/`.opencode/opencode.json`; change `.agents/mcp.json` and run `sync`.

### P-mode: Submodule Parent/Child Layout

Used by e.g. ms_rtc + `3rdparty/MediaServo`:

```bash
# Source lives in the submodule; generated layer and targets belong to the parent shell
python3 -m agents_kit --repo /path/to/parent sync \
  --source 3rdparty/MediaServo/.agents \
  --target-root . \
  --targets .agents/targets.json

python3 -m agents_kit --repo /path/to/parent check --json \
  --source 3rdparty/MediaServo/.agents \
  --target-root . \
  --targets .agents/targets.json
```

- P-mode paths resolve relative to `--repo` (or absolute).
- MCP merge order: catalog defaults < project `<source>/mcp.json` < parent `<target-root>/.agents/mcp.json` override.
- Parent owns generated outputs under `--target-root`; never writes into the submodule source `.agents/`.
- P-mode renders MCP and enabled host adapters into the target root; submodule source `.agents/` stays read-only. For explicit multi-level submodule/nested workspaces, use `agents-kit workspace init` (root-only), `workspace adopt --check/--write` (discover nested real `.agents/` members), `workspace lock --write` (root member-lock ledger), `workspace upgrade` (atomic member upgrades/ledger refresh) or `workspace promote-memory` (explicit memory merge/copy) with `.agents/workspace.json` instead of chaining P-mode flags. If any write is interrupted, run `agents-kit recover` then `agents-kit recover --write` before resuming.

### Developer Override of an Installed / Project Entry

```bash
# Run checkout code against a project without changing lock or installed package
PYTHONPATH=/path/to/AgentsKit python3 -m agents_kit --repo /path/to/project check --json

# Test the project shim (POSIX: copy templates/agents-kit.shim.tmpl -> tools/agents-kit;
# Windows: copy templates/agents-kit.shim.cmd.tmpl -> tools\agents-kit.cmd)
cd /path/to/project
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit mcp status --json

# Explicit executable/artifact override (shim or CLI dev identity)
AGENTS_KIT_BIN=/path/to/agents-kit.pyz tools/agents-kit status

# Refuse all dev overrides in CI/production hooks
AGENTS_KIT_FORBID_DEV=1 tools/agents-kit check --json
AGENTS_KIT_FORBID_DEV=1 AGENTS_KIT_DEV=/path/to/AgentsKit python3 -m agents_kit --repo . status
```

Dev mode prints `[agents-kit DEV] <version> (<path>) dirty=<bool>` to stderr and reports `tool.source="dev"`/`dirty` in `status --json`. `--repo` selects the project; `--source/--target-root/--targets` select P-mode paths; `AGENTS_KIT_DEV` selects the implementation — they are different concerns. `AGENTS_KIT_FORBID_DEV=1` blocks `AGENTS_KIT_DEV`, `AGENTS_KIT_BIN`, and `--kit-bin`.

### Language Switching

```bash
python3 -m agents_kit --lang zh-CN status --repo /path/to/project
AGENTS_KIT_LANG=zh-CN python3 -m agents_kit mcp list --repo /path/to/project
python3 -m agents_kit --lang zh-CN --help
```

Default is English; resolution order is `--lang` > `AGENTS_KIT_LANG` > `en`. JSON keys/identifiers stay English; human messages/help are localized. Docs: root English files and `*.zh-CN.md` mirrors; `docs/` English and `docs/zh-CN/` mirrors.

---

### Interop with rulesync, Ruler and Other Hosts

AgentsKit keeps `.agents/` as the single source of truth and intentionally does not chase universal native host coverage (ADR-0044). Recommended interop patterns:

1. **Existing MCP entries in another tool's output:** import explicitly with `agents-kit adopt --from-mcp --write` (root `.mcp.json`) or `agents-kit adopt --from-opencode --write` (OpenCode config) and review the resulting `.agents/mcp.json`; use `sync --force` only when you intentionally overwrite unmanaged entries. Import never reads `.agents/mcp.local.json`.
2. **rulesync / Ruler already used in the repo:** choose one canonical source. Preferred: keep `.agents/` (and AgentsKit `targets.json`) canonical and treat rulesync/Ruler output as downstream consumers of the exported rules/skills/agents (for example `.agents/rules/`, `.agents/skills/`, `.opencode/agents/`), or migrate once and keep only one source committed. Do not let two tools both claim ownership of the same generated files.
3. **Unsupported host:** do not add a native adapter ad hoc. Use the existing adapters (OpenCode/project MCP/CodeBuddy/Qoder), a small project-owned export script invoked outside `agents-kit sync`, or document an owner-approved adapter ADR. Generated files outside kit-managed outputs stay unmanaged; never create a second hidden config tree.
4. **Cleanup after switching tools:** remove tool-specific legacy files deliberately and run `agents-kit sync --prune`/`check --json` to verify stale kit outputs are gone and the canonical tree stays clean.

### Using init with root documents

`agents-kit init --with-root-docs` creates a minimal root `AGENTS.md` via the shared minimal-document renderer with all three marker regions (skills, memory, MCP); it refuses to overwrite an existing file. `init` also ensures `.cache/agents-kit/` is ignored in `.gitignore`. Run `agents-kit sync` afterwards to populate the markers. Without the flag, root docs are only updated when they already contain marker pairs (or when a memory backend or eligible MCP server is active).

### Memory refresh (basic-memory)

Canonical memory stays `.agents/memorys/**/*.md` (decisions append-only with supersedes/amends notes; run a secret precheck; keep speculation in chat/plans). MCP is read-only search; write durable facts with normal guarded edits, then run `agents-kit sync` to refresh the recursive cache mirror, then run the configured `memory-index` task to rebuild search (search-only pre-index for text-only probes: `basic-memory reindex --search --project main`). `sync` never runs the indexer. Keep the local FastEmbed cache per repo; for offline/operator hybrid searches prewarm the cache and set `HF_HUB_OFFLINE=1`. If the cache or MCP is unavailable, read/grep `.agents/memorys/*.md` directly. Pin `basic-memory == 1.1.0` (11 read-only tools); unknown versions/tool drift fail closed.

### MCP Usage Report (Read-Only Advisory)

`sync` materializes `templates/mcp-usage-report.py.tmpl` to git-ignored `.cache/agents-kit/tools/mcp-usage-report.py` when at least one MCP server is enabled and writes `.cache/agents-kit/mcp-sync.json`. The standalone Python 3.8+ stdlib report never runs in `check`/CI and never mutates host data. It defaults to a private SQLite online-backup snapshot of OpenCode's database; pass `--db PATH` (or `OPENCODE_DB`/`--discover-db-via-opencode`) and bounds such as `--max-db-bytes 12G --max-wal-bytes 1G --max-rows 5000000 --timeout-seconds 600`. P-mode accepts `--source-dir`/`--targets` (matching sync `--source`/`--targets`) to resolve the freshness stamp; use `--snapshot-mode quiesced-copy` only with a quiescent database (or explicit `--quiesce-confirm`). Human output supports `--lang en|zh-CN`; JSON keys stay English. The report emits schema 1 JSON, never prompt/args/secrets/session IDs, skips malformed/oversized rows with sanitized warnings, and fails closed on stale/missing stamps or unsupported schemas. On Windows invoke with `py -3`.

For the supported CLI view over this cache, run `agents-kit mcp usage [--since 7d] [--json]` (one-shot) or `agents-kit mcp usage --watch --interval 30` (POSIX TTY only). The CLI verifies the cache against the immutable bundled template and executes a private verified copy with isolated subprocess/env flags; `--db`, `--server`, `--all-projects`, `--now` (one-shot), P-mode flags, and strict `--lang en|zh-CN` map to the report. Missing/tampered cache fails closed with exit 2 and a `agents-kit sync` hint. Watch keeps the last frame with `STALE` for transient report errors, restores the cursor on every exit (Ctrl-C 130, SIGTERM 143, SIGHUP 129), and fails closed on Windows watch; see the CLI reference and ADR-0057.

### MCP Usage Rollout Runbook

1. Capture the pre-rollout baseline before syncing triggers/router: pin `rollout_start` in `docs/plans/2026-12-28-mcp-usage-assurance-rollout-record.md` and run the report with `--now <rollout_start-UTC-ISO>` over the historical window (`--since 14d`). Do not use post-rollout sessions as baseline.
2. Run the trial for at least 14 days AND at least 10 project sessions in scope. Below that floor the result is `inconclusive` and no server may be disabled.
3. For eligible, non-derived servers with zero calls after the floor is met, record the per-server calls/failures, session denominator, decision, owner/date and report evidence hash, then disable with `agents-kit mcp disable <name>` and `agents-kit sync`.
4. Re-enabling a server with `agents-kit mcp enable <name>` + `sync` regenerates the cached report when the enabled set becomes non-empty; derived memory servers are never disable-advised. Use `py -3` on Windows and the same report options documented above.

## Troubleshooting

| Symptom | Cause / Fix |
|---|---|
| `repo path is not a directory` (exit 2) | Create the target directory first; `--repo` must exist and be a directory (absolute or relative to cwd) |
| `sync: no .agents/targets.json found ...` (exit 2) | Run `init` first or pass `--repo`/`--targets` pointing at an initialized project |
| `missing .agents/mcp.json` / `MCP_CONFIG_MISSING` | Run `init` or create schema 2 `.agents/mcp.json`; `mcp enable` requires initialized targets + config |
| `mcp enable/disable` exits 2 | Unknown server name, uninitialized repo, or legacy schema 1 (run `adopt --write` first) |
| `sync` exits 2 with unmanaged MCP entries | Existing `.mcp.json`/OpenCode contains servers not in `.agents/mcp.json`; import with `agents-kit adopt --from-mcp`/`--from-opencode --write` or overwrite explicitly with `agents-kit sync --force` |
| `sync` exits 2 on a `.jsonc` OpenCode config | JSONC comments/trailing commas cannot be preserved on rewrite; use a pure JSON config or remove them before syncing |
| `check` exit 1 with `MCP_DRIFT` | Generated `.mcp.json`/opencode `mcp` differs from `.agents/mcp.json`; run `sync` (never hand-edit generated files) |
| `MCP_DISABLED_RESIDUE` | A disabled server remains in generated layer; run `sync` to remove it |
| `MCP_LAUNCHER_MISSING` | Restore the platform launcher wrapper (`scripts/agents/mcp-launch.sh` on POSIX, `scripts/agents/mcp-launch.cmd` on Windows) and its `mcp-launch.py` core (for example re-run `init` on a fresh copy), or configure an explicit `command` |
| `MCP_PROVIDER_MISSING` | Enable `local-mcap` only after adding a project provider at `scripts/agents/mcp-mcap.py` / `3rdparty/MediaServo/scripts/agents/mcp-mcap.py` (or set `provider_path` / explicit `command`) |
| Launcher reports missing provider/node/pixi | Install/configure node/npx/pixi or provide provider/command; launcher is offline by default; run `agents-kit mcp setup` for project-local installs or keep offline caches/`command` overrides (explicit `allow_fetch: true` opts into network) |
| `local-serena` exits with pixi `found pyproject.toml without tool.pixi section` | The repository has `pixi` but no project pixi manifest. Add a project-owned `pixi.toml` (or `[tool.pixi]` section) defining a `serena` environment (Python >=3.11, `serena-agent==2.1.0`) and task `mcp-serena = "serena start-mcp-server --context=ide --project-from-cwd"`; then run `sync`/reload the MCP host. `pixi` binary presence alone is not readiness |
| `local-playwright` missing from the MCP panel | Catalog default is disabled, but this repository explicitly enables `local-playwright` in `.agents/mcp.json`; other projects enable it with `agents-kit mcp enable local-playwright` then `sync`, verify node/Chromium with `doctor`, and reload the host session |
| Host MCP panel shows `remote-desktop` not in repository config | It is a host/session-injected server (for example Orca Remote Desktop), not defined in `.agents/mcp.json`, the built-in catalog or generated files; `agents-kit check`/`sync` do not manage it |
| `MCP_LOCAL_SECRET_LEAK` | Remove secrets from tracked config/generated files; move local env overrides to untracked `.agents/mcp.local.json` and run `sync` |
| `MCP_LEGACY_SCHEMA` warning | `.agents/mcp.json` uses schema 1 `mcpServers`; run `adopt --write` then `sync` |
| `MCP_UNKNOWN_SERVER` | Custom entry has no command/url, enabled stdio missing command, or remote missing url; check `.agents/mcp.json` |
| Guard error: forbidden path / symlink / traversal (exit 2) | Remove symlinks along generated paths, avoid writing canonical `.agents/` with `sync`, and check `forbidden_paths` in targets |
| `check` reports governance findings | Fix per finding code/path; `check` runs MCP + lightweight skills/rules/memory/drift gates (including adapter drift/stale, root marker content and pack ledger) and `--nested` read-only report; `upgrade` plans/applies upgrades and opt-in rejects for packs + mapped `lock.files` templates (unknown `lock.files` fail closed) |
| `packs install` conflict (exit 1) | Existing file differs from pack content or is managed by another pack/symlink/directory; conflicts fail closed with no writes; inspect the reported path (symlink/directory and cross-pack conflicts are not forceable) |
| `ADAPTER_STALE` | A kit-generated host output no longer matches a `.agents/` source; review then run `sync --prune` or `workspace sync --prune` |
| `TRANSACTION_JOURNAL_PENDING` / `TRANSACTION_JOURNAL_INVALID` | A guarded write was interrupted or left a journal under `.cache/agents-kit/transaction/`; inspect with `agents-kit recover` (read-only), then run `agents-kit recover --write` to restore active files and clear the journal. If `INVALID`, inspect/fix the reported manifest/backup path or hash failure before retrying; never delete a suspicious journal blindly |
| Write command exits 2 with `unfinished transaction journal` | A previous transaction needs recovery; run `agents-kit recover` to review and `agents-kit recover --write` to restore/clean before retrying the write |
| `WORKSPACE_*` errors | Fix `.agents/workspace.json` members/paths/parents/cycles/depth or the reported aggregate conflict; bootstrap with `workspace init` or `workspace adopt --check`/`--write` (never overwrites existing manifests); refresh root `.agents/workspace.lock` with `workspace lock --write` or `workspace upgrade`; share memory only via explicit `workspace promote-memory` (plan default, `--write` applies, copy overwrite requires `--force`); `workspace validate` reports the exact code/path; `workspace sync` refuses writes until validation is clean |
| `ADAPTER_DRIFT` / `ADAPTER_GENERATED_MISSING` | Generated host adapter output differs or is missing; edit sources under `.agents/` (or host paths/delivery in `targets.json`) and run `sync` |
| `sync`/`check` works in checkout but fails from a copied standalone pyz/wheel | Rebuild with current `scripts/build_release.py`/`pip wheel` (assets embedded); verify `AGENTS_KIT_ASSETS` is not pointing to a stale/partial directory |
| `AGENTS_KIT_FORBID_DEV=1` error (exit 2) | Unset `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`; forbidden by policy for CI/production |
| `--lang fr` warns and falls back to English | Only `en` and `zh-CN` are supported |
| Windows launcher/shim usage | Use `scripts\agents-kit.cmd` / `tools\agents-kit.cmd` and `py -3 -m agents_kit` (or `python`); generated `sync` uses `cmd /c scripts\agents\mcp-launch.cmd <name>`. Install Python 3.8+; `.cmd` wrappers need no POSIX shell |
| Shared checkout switched OS shows `MCP_DRIFT` / `MCP_LAUNCHER_MISSING` | Generated launcher wrapper is platform-specific (`.sh` vs `.cmd`); run `sync` on the current OS and ensure both launcher files exist (re-run `init` on a fresh copy if needed) |

---
