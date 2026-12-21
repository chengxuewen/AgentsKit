# AgentsKit Handbook (Quick Reference)

English | [简体中文](MANUAL.zh-CN.md)

For two audiences:

- **Users**: onboard, sync, validate and upgrade AgentsKit in business repositories.
- **Developers**: iterate on AgentsKit itself and override installed versions for testing.

Full protocol: [PROTOCOL.md](PROTOCOL.md). Full design: [docs/README.md](docs/README.md).

---

## 1. User Handbook

### 1.1 First-time onboarding (new project)

Pin a version; do not clone the source repo by hand:

```bash
# Option A: one-off execution (once published)
uvx --from "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0" agents-kit init \
  --hosts opencode,project

# Option B: pin in project dependencies
pip install "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0"
agents-kit init --hosts opencode,project

# Option C: offline host (copy wheel to internal network first)
pip install --no-index --find-links /path/to/wheels agents-kit==0.1.0
agents-kit init --hosts opencode,project
```

Commit to the project:

```text
.agents/  (targets.json, kit.lock, rules/, skills/, agents/, memorys/, mcp.json)
AGENTS.md  SKILL.md  CONSTRAINTS.md
.mcp.json  .opencode/opencode.json  .opencode/agents/ ...
scripts/agents/mcp-launch.py  (cross-platform MCP launcher core)
scripts/agents/mcp-launch.sh  (POSIX wrapper)  scripts/agents/mcp-launch.cmd  (Windows wrapper)
```

**Cross-platform:** the CLI runs on Linux, macOS and Windows with Python 3.8+. On Windows use `py -3 -m agents_kit` (or `python -m agents_kit`) and `scripts\agents-kit.cmd`; the generated MCP launcher includes a shared Python core (`mcp-launch.py`) plus POSIX `.sh` and Windows `.cmd` wrappers, and a Windows shim template is available at `templates/agents-kit.shim.cmd.tmpl`.

`init` defaults to explicit schema 2 `.agents/mcp.json` for the four built-ins (codegraph/serena enabled, playwright/mcap disabled) and generates the executable launcher. Select servers at init with `--mcp`:

```bash
agents-kit init --mcp all                       # enable all four built-ins
agents-kit init --mcp none                      # explicit four entries, all disabled
agents-kit init --mcp local-playwright,local-mcap
```

Add `agents-kit check` to pre-commit/CI and pin the same version.

### 1.2 Daily commands

```bash
agents-kit packs install minimal        # install curated presets into .agents/ (profile or pack ids)
agents-kit packs install skills/repo-audit --dry-run --diff  # preview source install
agents-kit packs install --adopt rules/common               # bootstrap existing customized repo (record overrides)
agents-kit sync                # re-render all enabled hosts from .agents/ (MCP + OpenCode/CodeBuddy/Qoder adapters)
agents-kit sync --dry-run --diff  # preview generated-layer changes without writing
agents-kit check              # read-only gates (MCP + adapter drift + lightweight governance gates)
agents-kit check --json        # CI / full local check; findings as JSON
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

`mcp enable`/`disable` never touch generated files and exit 2 for unknown names or uninitialized repos. `local-mcap` requires a project-owned provider implementation (`scripts/agents/mcp-mcap.py`, MediaServo path) or an explicit `command` override; AgentsKit does not copy MediaServo code or auto-install tools. The launcher core `scripts/agents/mcp-launch.py` (invoked via `.sh` on POSIX or `.cmd` on Windows) resolves catalog/project/local config and execs/spawns the target (clear error if a dependency/provider is missing).

### 1.3 Upgrading skills / rule templates

`agents-kit upgrade` is currently a placeholder (exits 2; tracked in the backlog). Manage skills/rule-template presets today with `packs install` (use `--adopt` to record existing customizations as explicit local overrides), then `sync` and `check`:

```bash
agents-kit packs install <profile|pack-id...>            # add or update preset files
agents-kit packs install <profile|pack-id...> --adopt    # bootstrap existing customized repo (record overrides)
agents-kit sync
agents-kit check
git add -A && git commit -m "chore(agents): update preset packs"
```

- Locally modified/overridden pack files are preserved and reported/recorded; symlink/directory and cross-pack conflicts fail closed with no writes. `pack upgrade`/3-way merge is not implemented yet.
- Commit `.agents/kit.lock` and generated changes together.

Planned `upgrade` flow (not yet implemented; current `upgrade` exits 2):

```bash
agents-kit upgrade --to 1.2.0 --dry-run   # planned: preview changes and conflicts
agents-kit upgrade --to 1.2.0             # planned: update kit-managed files and kit.lock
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
agents-kit check --nested      # opt-in read-only nested-project report
```

### 1.6 FAQ

| Problem | Fix |
|---|---|
| `check` reports generated drift | Run `agents-kit sync` then `check` again; never hand-edit generated files |
| Missing locked artifact | Copy from Gitee Release into `~/.cache/agents-kit/<version>/`, or use offline wheel/vendor |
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

`--repo PATH` selects the target project/workspace root (default cwd; absolute/relative, must be a directory; accepted before or after subcommands). It is not a P-mode path override (`--source`/`--target-root`/`--targets` are used by `sync`/`check` for single-hop submodule layouts) and does not replace `AGENTS_KIT_DEV` (which chooses which AgentsKit implementation runs). Multi-level submodule/nested workspaces use `<root>/.agents/workspace.json` with `agents-kit workspace list/validate/check/sync`: children stay read-only, the root owns the aggregated generated layer, and ancestor memory is exposed only as read-only excerpts. `-h`/`--help` explains this in English and zh-CN.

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
# test dev install-cache -> sync -> check on a project copy (upgrade is still a placeholder)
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
- Hooks: `.githooks/commit-msg` enforces `scripts/commit-lint.py`; `.githooks/pre-commit` runs `agents-kit check`, relative Markdown link check and the full stdlib unit test suite. AI agents follow the same rules and must run validation before committing. CI (`.github/workflows/ci.yml`) runs the same gates on the OS/Python matrix with `AGENTS_KIT_FORBID_DEV=1`.
- Self-governance: this repository dogfoods `.agents/` — `.agents/targets.json`, `.agents/mcp.json` (codegraph/serena enabled; playwright/mcap disabled), `.agents/rules/common/*`, `.agents/skills/{self-governance,repo-audit,doc-audit,adjudication-walkthrough,memory-curation}`, `.agents/agents/{code-reviewer,maintainer}.md`, `.agents/memorys/*`, with `AGENTS.md` as the hub (markers `agents-skills`/`agents-memory`). Generated MCP files, OpenCode v2 role cards and root marker regions come from `sync`; `check` drift-checks them, and `sync --prune` removes stale kit-generated host outputs (ADR-0021). Presets are self-hosted with `.agents/kit.lock` (`agents-kit packs install --adopt` for this repo, ADR-0024); local customizations are recorded overrides. See [AGENTS.md](AGENTS.md), [ADR-0006](docs/adr/0006-commit-conventions-and-self-governance.md), [ADR-0019](docs/adr/0019-packs-install-and-multihost-adapters.md), [ADR-0021](docs/adr/0021-post-review-hardening.md), [ADR-0024](docs/adr/0024-self-hosting-pack-bootstrap.md) and [ADR-0026](docs/adr/0026-memory-architecture.md).
- Decisions from the 2026-12-21 one-by-one adjudication are recorded in [ADR-0007](docs/adr/0007-opencode-mcp-format-compatibility.md) through [ADR-0026](docs/adr/0026-memory-architecture.md) and tracked in [.agents/memorys/backlog.md](.agents/memorys/backlog.md); this handbook describes current v0.1.0 behavior and labels placeholders explicitly.
- Memory architecture (ADR-0026): cold `.agents/memorys/*.md` is canonical; optional standalone `scripts/agents/memory-cache.py` builds a disposable SQLite FTS5 cache in git-ignored `.cache/agents-kit/memory/` (`index`/`rebuild`/`search`/`context`/`status`/`propose`) and is never imported/packaged by core; `propose` writes staging JSON only and never `.agents/`; external engines are optional MCP recipes (ReMe preferred; Basic Memory optional external read-only AGPL tool, no bundling/vendoring/auto-install). See [docs/10-memory-architecture.md](docs/10-memory-architecture.md).
- Built-in presets live in [packs/](packs/README.md): 22 common rules + 16 language/domain rule packs, 46 skills, 26 expert roles with output/stop contracts, 10 declarative teams with stop/handoff metadata, memory templates, `index.json`/profiles and an optional namespace policy; install them with `agents-kit packs install <profile|pack-id...>` (conflicts fail closed with no writes; `--adopt` records explicit local overrides and installs missing pack files; `--force` resets overrides; symlink/directory and cross-pack conflicts are not forceable; dev mode does not write `kit.lock`). See [docs/09-preset-landscape.md](docs/09-preset-landscape.md), [packs/EVALUATION.md](packs/EVALUATION.md) and [packs/NOTICE.md](packs/NOTICE.md). Pack `upgrade`/3-way merge, remote shared packs and host expansion remain roadmap work (ADR-0021).
