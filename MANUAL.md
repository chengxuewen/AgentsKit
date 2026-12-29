# AgentsKit Handbook (Quick Reference)

English | [简体中文](MANUAL.zh-CN.md)

For two audiences:

- **Users**: onboard, sync, validate and upgrade AgentsKit in business repositories.
- **Developers**: iterate on AgentsKit itself and override installed versions for testing.

Full protocol: [PROTOCOL.md](PROTOCOL.md). CLI reference: [docs/12-cli-reference.md](docs/12-cli-reference.md). Config reference: [docs/13-configuration-reference.md](docs/13-configuration-reference.md). Recipes: [docs/14-recipes-and-troubleshooting.md](docs/14-recipes-and-troubleshooting.md). Full design: [docs/README.md](docs/README.md).

---

## 1. User Handbook

### 1.1 First-time onboarding (new project)

Current v0.1.0 is distributed from the source checkout or local builds; public package index, pinned git install and Gitee Release uploads are planned (not yet published). Use a shared external checkout or a pinned git submodule (see [docs/05-distribution.md](docs/05-distribution.md)):

```bash
# Option A: shared external checkout (recommended day-to-day)
git clone https://gitee.com/chengxuewen/AgentsKit.git ~/tools/AgentsKit
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project init --hosts opencode,project
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project sync
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project check --json

# Option B: pinned git submodule in the target project
git -C /path/to/project submodule add https://gitee.com/chengxuewen/AgentsKit.git tools/AgentsKit
python3 /path/to/project/tools/AgentsKit/scripts/dev.py --repo /path/to/project init \
  --languages rust,cpp --hosts opencode,project
```

Planned distribution (not yet available): `uvx --from "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0" agents-kit ...`, `pip install "git+..."`, or an offline PyPI wheel. For local testing, build `.pyz`/`.whl` artifacts with `scripts/build_release.py` or `pip wheel`.

What goes into the project:

```text
after init:   .agents/targets.json, .agents/mcp.json, .agents/mcp.local.json.example,
              .agents/rules/** (declared initial rule packs),
              scripts/agents/mcp-launch.py + mcp-launch.sh + mcp-launch.cmd
after sync:   .mcp.json, .opencode/opencode.json, .opencode/agents/*,
              generated AGENTS.md / AGENTS.zh-CN.md marker regions
after packs:  .agents/kit.lock `packs` ledger + matching template `files` baselines (init does not create kit.lock)
```

**Cross-platform:** the CLI runs on Linux, macOS and Windows with Python 3.8+. On Windows use `py -3 -m agents_kit` (or `python -m agents_kit`) and `scripts\agents-kit.cmd`; the generated MCP launcher includes a shared Python core (`mcp-launch.py`) plus POSIX `.sh` and Windows `.cmd` wrappers, and a Windows shim template is available at `templates/agents-kit.shim.cmd.tmpl`.

`init` defaults to explicit schema 2 `.agents/mcp.json` for the four built-ins (codegraph/serena enabled, playwright/mcap disabled) and generates the executable launcher. Pinned npm/pixi launchers fetch/install on launch by default for out-of-box use; set `allow_fetch: false` (global/per-server in `.agents/mcp.json`/`.agents/mcp.local.json`) or `AGENTS_KIT_MCP_OFFLINE=1` for strict offline mode (`npx --offline` preflight / `pixi --as-is`). Select servers at init with `--mcp`:

```bash
agents-kit init --mcp all                       # enable all four built-ins
agents-kit init --mcp none                      # explicit four entries, all disabled
agents-kit init --mcp local-playwright,local-mcap
agents-kit init --memory                        # default memory backend (basic-memory)
agents-kit init --memory sqlite-fts5            # offline stdlib fallback backend
```

Add `agents-kit check` to pre-commit/CI and pin the same version.

### 1.2 Daily commands

```bash
agents-kit packs list                   # list built-in profiles and pack catalog entries
agents-kit packs info standard          # inspect a profile (packs/closure) or pack id (metadata/files)
agents-kit packs install minimal        # install curated presets into .agents/ (profile or pack ids)
agents-kit packs install skills/review-change  # workflow pack auto-installs required specialist skill packs
agents-kit packs install skills/repo-audit --dry-run --diff  # preview source install
agents-kit packs install --adopt rules/common               # bootstrap existing customized repo (record overrides)
agents-kit packs install --declared                          # refresh all packs declared in targets.json
agents-kit sync                # re-render all enabled hosts from .agents/ (MCP + OpenCode/CodeBuddy/Qoder adapters)
agents-kit sync --dry-run --diff  # preview generated-layer changes without writing
agents-kit check              # read-only gates (MCP + adapter drift + lightweight governance gates)
agents-kit check --json        # CI / full local check; findings as JSON
agents-kit workspace init      # create root-only .agents/workspace.json manifest
agents-kit workspace adopt --write  # discover nested real .agents/ members and write manifest
agents-kit workspace lock --write  # record root .agents/workspace.lock member-lock snapshot
agents-kit workspace upgrade --dry-run  # plan workspace-wide member upgrades and ledger refresh
agents-kit workspace promote-memory --from root --to child --files status --write  # explicit memory promotion
agents-kit workspace list      # explicit multi-workspace members/inheritance/memory summaries
agents-kit workspace check --json  # workspace member gates + root generated-layer drift
agents-kit workspace sync      # render root generated layer from aggregated workspace sources
agents-kit status --json       # read-only status incl. MCP summary for humans or Orca panels
agents-kit doctor              # env, Python, git, lock, node/pixi/provider diagnostics (read-only)
agents-kit --lang zh-CN status # Chinese CLI output (or AGENTS_KIT_LANG=zh-CN)
```

### 1.2.1 MCP servers (schema 2)

Built-ins in `packs/mcp/servers.json` (schema 2): `local-codegraph` (npm 1.6.7, node), `local-playwright` (npm 0.0.82, node+chromium), `local-serena` (pixi env serena/task mcp-serena 2.1.0, pixi), `local-mcap` (project provider MediaServo; python3 + provider, e.g. `scripts/agents/mcp-mcap.py`).

`.agents/mcp.json` schema 2:

```json
{
  "schema": 2,
  "launcher": "scripts/agents/mcp-launch.sh",
  "servers": {
    "local-codegraph": {"enabled": true},
    "local-playwright": {"enabled": false},
    "local-serena": {"enabled": true},
    "local-mcap": {"enabled": false},
    "custom-stdio": {"enabled": true, "type": "stdio", "command": "my-mcp", "args": ["--serve"]}
  }
}
```

- Omitted built-ins use catalog `default_enabled`; project overrides (`command`/`args`/`version`/`env`) override catalog defaults; parent P-mode overrides win over project config when applicable.
- Legacy schema 1 (`mcpServers`) is readable; `status`/`adopt --check` report it and `adopt --write` migrates to schema 2.
- `.agents/mcp.local.json` is runtime-only for the launcher (local env/secrets overrides); `check` may read it read-only for leak scanning and never echoes values; it is never rendered into tracked files.

```bash
agents-kit mcp list --json                  # catalog + current selection + dependency availability
agents-kit mcp status --json                # enablement/source/dependencies + generated consistency
agents-kit mcp disable local-playwright     # edits only <repo>/.agents/mcp.json
agents-kit sync && agents-kit check         # apply selection to generated layer, then validate
agents-kit mcp enable local-mcap            # next check reports error until provider/explicit command exists
```

`mcp enable`/`disable` never touch generated files and exit 2 for unknown names or uninitialized repos. `local-mcap` requires a project-owned provider implementation (`scripts/agents/mcp-mcap.py`, MediaServo path) or an explicit `command` override; AgentsKit does not copy MediaServo code. The launcher core `scripts/agents/mcp-launch.py` (invoked via `.sh` on POSIX or `.cmd` on Windows) resolves catalog/project/local config and execs/spawns the target (clear error if a dependency/provider is missing); built-in npm/pixi fetch policy defaults to allowed with explicit offline opt-out (ADR-0031).

### 1.3 Upgrading skills / rule templates

`agents-kit upgrade --to <version> --dry-run [--json]` provides read-only planning; non-dev `upgrade --to <version>` strictly applies clean plans (conflicts/unavailable packs block with zero writes), and `--write-rejects` writes only `.rej` candidates for conflicts (ADR-0039). Multi-file writes use a durable repo-local transaction journal under `.cache/agents-kit/transaction/`; if interrupted, `agents-kit recover` inspects it read-only and `agents-kit recover --write` restores active files/cleanup; `check` reports `TRANSACTION_JOURNAL_PENDING`/`INVALID` (ADR-0043). Manage skills/rule-template presets directly with `packs install` (use `--adopt` to record existing customizations as explicit local overrides), then `sync` and `check`:

```bash
agents-kit packs install <profile|pack-id...>            # add or update preset files
agents-kit packs install <profile|pack-id...> --adopt    # bootstrap existing customized repo (record overrides)
agents-kit packs install --declared [--adopt]            # refresh declared packs (bootstrap when combined with --adopt)
agents-kit sync
agents-kit check
git add -A && git commit -m "chore(agents): update preset packs"
```

- Locally modified/overridden pack files are preserved and reported/recorded; symlink/directory and cross-pack conflicts fail closed with no writes. `upgrade --dry-run` reports update/create/delete/preserve_override/conflict for packs and update/unchanged/conflict for mapped `lock.files` template targets (unknown paths fail closed); non-dev `upgrade` applies only clean plans; blocked apply writes nothing (use `--write-rejects` explicitly for `.rej` candidates).
- Commit `.agents/kit.lock` and generated changes together.

Current `upgrade` flow:

```bash
agents-kit upgrade --to 0.1.0 --dry-run   # read-only preview of actions/conflicts/version updates
agents-kit upgrade --to 0.1.0 --dry-run --json
agents-kit upgrade --to 0.1.0             # apply clean plan; conflicts/unavailable packs block with zero writes
agents-kit upgrade --to 0.1.0 --write-rejects  # write .rej candidates for conflicts only (no managed/lock changes)
agents-kit recover                             # inspect a pending durable transaction journal (read-only)
agents-kit recover --write                     # restore active journal files and clear the journal
```

### 1.4 Migrating existing repos

```bash
agents-kit adopt --check        # read-only detection of legacy targets path/schema
agents-kit adopt --write        # migrate to .agents/targets.json schema 3
agents-kit sync
agents-kit check
```

### 1.5 Submodules / worktrees

```bash
# Parent shell + submodule source (e.g. ms_rtc + 3rdparty/MediaServo)
agents-kit sync --source 3rdparty/MediaServo/.agents \
  --target-root . --targets .agents/targets.json

# Generated-layer consistency across Git worktrees
agents-kit check --worktrees   # validate all registered Git worktrees
```

### 1.6 FAQ

| Problem | Fix |
|---|---|
| `check` reports generated drift | Run `agents-kit sync` then `check` again; never hand-edit generated files |
| Missing locked artifact | Public Gitee Release feed is not published yet; use checkout/submodule, build locally with `scripts/build_release.py`, or install a local artifact with `dev install-cache` |
| Dev mode leaked into CI | Set `AGENTS_KIT_FORBID_DEV=1` in CI/pre-commit |
| Legacy targets path in old repo | Run `adopt --check`, confirm the plan, then `adopt --write` |
| Need Chinese output/docs | CLI: `--lang zh-CN` / `AGENTS_KIT_LANG=zh-CN`; docs: `*.zh-CN.md`, `docs/zh-CN/` |
| `mcp enable local-mcap` then `check` fails | Add a project provider (`scripts/agents/mcp-mcap.py` / MediaServo path) or set an explicit `command` in `.agents/mcp.json`; kit does not vendor MediaServo |
| `check` reports MCP drift/disabled residue | Run `agents-kit sync`; generated `.mcp.json`/opencode `mcp` must match `.agents/mcp.json` |
| Want to operate on another repo | Use `--repo PATH` (before or after subcommand); distinct from `--source/--target-root/--targets` and `AGENTS_KIT_DEV` |

---

## 2. Developer Handbook

### 2.1 Local development

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git
cd AgentsKit
python3 -m agents_kit --version
python3 -m agents_kit status --json
python3 -m unittest discover -s tests
```

Zero third-party dependencies; code must stay compatible with Python 3.8+.

### 2.2 Overriding installed versions (no lock change, no reinstall)

`--repo PATH` selects the target project/workspace root (default cwd; absolute/relative, must be a directory; accepted before or after subcommands). It is not a P-mode path override (`--source`/`--target-root`/`--targets` are used by `sync`/`check` for single-hop submodule layouts) and does not replace `AGENTS_KIT_DEV` (which chooses which AgentsKit implementation runs). Multi-level submodule/nested workspaces use `<root>/.agents/workspace.json` with `agents-kit workspace init/adopt/lock/upgrade/promote-memory/list/validate/check/sync`: `init` creates a root-only manifest, read-only-by-default `adopt --write` discovers nested real `.agents/` members (never overwrites an existing manifest), plan-by-default `lock --write` records root `.agents/workspace.lock`, explicit `workspace upgrade` atomically upgrades initialized members and refreshes the ledger (non-dev apply; source-only skipped; incomplete members block; `.rej` candidates available), explicit `promote-memory --write` merges/copies selected memory files to a target member (plan default; copy overwrites require `--force`; conflicts fail closed), children stay read-only for default workspace sync, the root owns the aggregated generated layer, `workspace check` verifies member lock/pack drift and ledger consistency, and ancestor memory is exposed only as read-only excerpts unless explicitly promoted. `-h`/`--help` explains this in English and zh-CN.

```bash
# Operate on any onboarded project directly from source (global --repo)
python3 -m agents_kit --repo /path/to/project check --json
python3 -m agents_kit --repo /path/to/project status
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project mcp list --json
python3 -m agents_kit mcp status --json --repo /path/to/project

# End-to-end test the project shim / hooks
cd /path/to/project
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --nested
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit sync --dry-run --diff
```

Prefer temporary copies/worktrees for write tests:

```bash
git -C /path/to/project worktree add /tmp/proj-test HEAD
python3 -m agents_kit --repo /tmp/proj-test sync
git -C /tmp/proj-test diff
```

### 2.3 Remote projects (ms_rtc / ModuKit / MSRCS, etc.)

```bash
rsync -a --delete --exclude .git --exclude __pycache__ \
  ./ 10.144.0.18-MSRTC-Ubuntu20-esxi:/tmp/AgentsKit-dev/
ssh 10.144.0.18-MSRTC-Ubuntu20-esxi \
  'cd /home/maxsense/Documents/ms_rtc && \
   PYTHONPATH=/tmp/AgentsKit-dev python3 -m agents_kit \
     --repo /home/maxsense/Documents/ms_rtc check --json'
```

### 2.4 Pre-release RC and release

```bash
# .python-version pins 3.8.19 for pyenv/pyenv-win; wrappers honor AGENTS_KIT_PYTHON and require >=3.8
./scripts/verify.sh                         # or scripts\verify.cmd on Windows
./scripts/build-release.sh --version 0.2.0rc1   # self-contained pyz + SHA256SUMS
python3 -m agents_kit dev install-cache dist/agents-kit-0.2.0rc1.pyz
# test dev install-cache -> sync -> check on a project copy (upgrade dry-run/apply/rejects available; dev mode is dry-run only)
```

Release (partially manual; release upload automation is future work): merge main → tag `vX.Y.Z` → CI currently runs tests/checks/links/commit-lint → build `.pyz`/`.whl`/`SHA256SUMS` locally and attach them to Gitee Release manually → update CHANGELOG.

### 2.5 Guardrails

- `AGENTS_KIT_FORBID_DEV=1` must be active in CI and production hooks.
- Dev mode must never write `kit.lock`; never write canonical tree or through symlinks.
- `check`/`status`/`doctor` are strictly read-only; `sync` executes no project scripts and performs no network access.
- Never render `.agents/mcp.local.json` or secrets into tracked files.
- Localization: all new CLI strings go through the message catalog (`en` + `zh-CN`); docs changes require both English and Chinese mirrors.
- Commit messages follow [docs/commit-conventions.md](docs/commit-conventions.md); never bypass `.githooks` with `--no-verify`.

### 2.6 Commit Conventions, Hooks and Repository Self-Governance

- Spec: [docs/commit-conventions.md](docs/commit-conventions.md) / [中文](docs/zh-CN/commit-conventions.md), grounded in Conventional Commits 1.0.0, Angular guidelines, commitlint, gitlint, Kubernetes guidelines and Pro Git. Format `<type>(<scope>): <subject>`; allowed types `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`; English lowercase imperative subject <= 72 chars, no trailing period; body explains what/why and actual validation (required by default, configurable via `.commitlint.json`); footers `BREAKING CHANGE:`/`Refs:`/`Closes:` etc.; one logical change per commit; no AI/tool signature by default.
- Commands:
  ```bash
  ./scripts/install-hooks.sh                              # sets core.hooksPath=.githooks (once per clone)
  python3 scripts/commit-lint.py --message-file .git/COMMIT_EDITMSG
  python3 -m unittest discover -s tests
  ```
- Hooks: `.githooks/commit-msg` enforces `scripts/commit-lint.py`; `.githooks/pre-commit` runs `agents-kit check --staged`, relative Markdown link check and the full stdlib unit test suite. AI agents follow the same rules and must run validation before committing. CI (`.github/workflows/ci.yml`) runs the same gates on the OS/Python matrix with `AGENTS_KIT_FORBID_DEV=1`.
- Self-governance: this repository dogfoods `.agents/` — `.agents/targets.json`, `.agents/mcp.json` (codegraph/serena/playwright enabled; mcap disabled), project-specific rules under `.agents/rules/agentskit/*`, all built-in capability content authored once under `.agents/` (17 rule packs / 105 rule files, 58 skills = 8 workflow entries + 50 specialists, 27 roles, 10 teams), local role `.agents/agents/maintainer.md`, `.agents/memorys/*`, with `AGENTS.md` as the hub (markers `agents-skills`/`agents-memory`/`agents-mcp`; generated skills index lists workflow entry skills first then all specialists, and `sync` renders all roles to `.opencode/agents/`). `packs/` is a thin catalog/profiles/templates/metadata layer; release builds assemble the logical embedded `packs/` tree from `.agents/` (ADR-0029/ADR-0030). Generated MCP files, OpenCode v2 role cards and root marker regions come from `sync`; `check` drift-checks them, and `sync --prune` removes stale kit-generated host outputs (ADR-0021). All capability presets are single-source under `.agents/` with `.agents/kit.lock` and zero recorded overrides (refresh ledger with `packs install --declared`, ADR-0024/ADR-0028/ADR-0029/ADR-0030); consumer projects get `PACK_SOURCE_UPDATED` / `PACK_SOURCE_UNAVAILABLE` warnings, `status --json.lock.packs_health` reports clean/stale/modified/missing/overridden/override_source_updated/source_unavailable health, and the self-host test enforces clean health, full capability availability and no duplicate content under `packs/`. See [AGENTS.md](AGENTS.md), [ADR-0006](docs/adr/0006-commit-conventions-and-self-governance.md), [ADR-0019](docs/adr/0019-packs-install-and-multihost-adapters.md), [ADR-0021](docs/adr/0021-post-review-hardening.md), [ADR-0024](docs/adr/0024-self-hosting-pack-bootstrap.md), [ADR-0026](docs/adr/0026-memory-architecture.md), [ADR-0027](docs/adr/0027-minimal-memory-backend-integration.md), [ADR-0028](docs/adr/0028-self-hosted-pack-freshness-and-declared-refresh.md), [ADR-0029](docs/adr/0029-single-source-preset-authoring-under-dot-agents.md), [ADR-0030](docs/adr/0030-audit-remediation-asset-and-path-hardening.md), [ADR-0031](docs/adr/0031-mcp-launcher-default-fetch-with-offline-opt-out.md), [ADR-0032](docs/adr/0032-solo-product-delivery-workflow-presets.md), [ADR-0033](docs/adr/0033-anti-ai-template-visual-design-workflow.md), [ADR-0034](docs/adr/0034-mattpocock-skills-engineering-disciplines-port.md), [ADR-0035](docs/adr/0035-external-ecosystem-scan-workflow.md), [ADR-0036](docs/adr/0036-ecosystem-scan-adoption-batch-1.md), [ADR-0037](docs/adr/0037-layered-workflow-entry-skills.md), [ADR-0038](docs/adr/0038-docs-and-cli-help-ia.md), [ADR-0039](docs/adr/0039-upgrade-plan-and-3way-contract.md), [ADR-0040](docs/adr/0040-workspace-init-and-adopt.md), [ADR-0041](docs/adr/0041-workspace-memory-promotion.md), [ADR-0042](docs/adr/0042-workspace-upgrade-and-lock-ledger.md) and [ADR-0043](docs/adr/0043-durable-transaction-journal.md).
- Decisions from the 2026-12-21 one-by-one adjudication and follow-ups are recorded in [ADR-0007](docs/adr/0007-opencode-mcp-format-compatibility.md) through [ADR-0043](docs/adr/0043-durable-transaction-journal.md) and tracked in [.agents/memorys/backlog.md](.agents/memorys/backlog.md); this handbook describes current v0.1.0 behavior and labels placeholders explicitly.
- Memory backend (ADR-0027): cold `.agents/memorys/*.md` remains canonical. Select a backend with `agents-kit init --memory [basic-memory|reme|sqlite-fts5|markdown|none]` (non-`none` also materializes memory templates/skill; MCP backends add `.cache/agents-kit/` to `.gitignore`), or add `"memory": "<backend>"` to `.agents/targets.json` (existing projects without templates run `packs install memorys/status ... skills/memory-curation`), then run `sync`; switch backends by editing that field and rerunning `sync` (no `memory` subcommand tree). Active backends default to a tiny `AGENTS.md` memory router (no digest), derive the backend-named MCP server (`local-memory-<backend>`, e.g. `local-memory-basic-memory`) into `.mcp.json`/`.opencode/opencode.json`, and keep cache assets under git-ignored `.cache/agents-kit/memory/<backend>/`. Default `basic-memory` is an external AGPL-3.0 MCP tool (install hint `uv tool install basic-memory`; `sync` mirrors cold memory into its cache workspace with read-only MCP tools); `reme` is an external Apache-2.0 MCP service (`pip install "reme-ai[core]"`); `sqlite-fts5` materializes an offline stdlib sidecar with stdio MCP `serve` (`memory_search`/`memory_get`/`memory_status`/`memory_propose`); `markdown`/`none` avoid MCP. External frameworks are never bundled/vendored/auto-installed; `check` is read-only and cache-independent. See [docs/10-memory-architecture.md](docs/10-memory-architecture.md).
- Built-in preset content (22 common rules + 16 language/domain rule packs, 58 skills = 8 thin workflow entry skills + 50 specialist skills, 27 expert roles with output/stop contracts, 10 declarative teams with stop/handoff metadata) is single-sourced in this repository under `.agents/`; [packs/](packs/README.md) is the thin catalog/distribution layer (`index.json`, profiles, optional policy, category docs, memory templates). Layered workflow model (ADR-0037, [docs/11-workflow-layering.md](docs/11-workflow-layering.md)): prefer one of 8 workflow entry skills (`deliver-feature`, `review-change`, `debug-fix`, `refactor-architecture`, `ui-delivery`, `security-release`, `research-decide`, `docs-governance`), which load required specialist skills phase by phase; direct specialist calls stay valid. `agents-kit -h`/`--lang zh-CN -h` explain this model. Install presets into a consumer project with `agents-kit packs install <profile|pack-id...>` (workflow packs transitively install required specialist packs) or refresh declared packs with `--declared` (conflicts fail closed with no writes; `--adopt` records explicit local overrides and installs missing pack files; `--force` resets overrides; symlink/directory and cross-pack conflicts are not forceable; dev mode does not write `kit.lock`; `--dry-run --diff` shows upstream changes versus recorded overrides without auto-merging; `targets.forbidden_paths` are honored). See [docs/09-preset-landscape.md](docs/09-preset-landscape.md), [docs/11-workflow-layering.md](docs/11-workflow-layering.md), [packs/EVALUATION.md](packs/EVALUATION.md) and [packs/NOTICE.md](packs/NOTICE.md). `upgrade` plan/apply/opt-in rejects are implemented for packs and mapped `lock.files` template targets with durable transaction journal/rollback on caught failures and `recover --write` after process death (`packs install` records matching kit template outputs in `lock.files`; customized files stay unmanaged); remote shared packs and host expansion remain roadmap work (ADR-0021/ADR-0039/ADR-0043).
