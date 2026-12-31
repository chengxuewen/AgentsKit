# 05 · Distribution Model: Developers vs Users

English | [简体中文](zh-CN/05-distribution.md)

## Core Principles

1. **One source of truth for development**: `gitee.com/chengxuewen/AgentsKit` owns engine, packs, tests and releases.
2. **Users consume immutable versions**: each project commits `.agents/kit.lock` pinning template version/hashes; tool version is pinned in dependencies/CI or cache; upgrades are explicit.
3. **Dev can override; release is reproducible**: `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin` override installed versions; CI/production sets `AGENTS_KIT_FORBID_DEV=1`.

## Two Artifact Types

| Artifact | Audience | Shape |
|---|---|---|
| `AgentsKit` source repo | Developers | Gitee main repo: Python source + single-source `.agents/` preset content + thin `packs/` metadata/templates + tests |
| Release artifacts | Users/CI | `agents-kit-<ver>.pyz`, `agents_kit-<ver>-py3-none-any.whl`, `SHA256SUMS` (Gitee Release) |
| Project lock and entry | User repos | `.agents/kit.lock` + optional `tools/agents-kit` shim; committed |

## How Users Consume It (No Manual Source Clone)

| Mode | When | Example |
|---|---|---|
| One-off runner | First `init` or ad-hoc run | `uvx --from "git+https://gitee.com/chengxuewen/AgentsKit.git@v0.1.0" agents-kit init ...` |
| Pinned project dependency | Long-lived projects (pixi/venv/requirements) | `pip install agents-kit==0.1.0` (internal index or wheel URL) |
| Offline wheel | Intranet / no Gitee access | `pip install --no-index --find-links /wheels agents-kit==0.1.0` |
| Release cache + shim | Multi-host / lock-version execution | Put `.pyz` in `~/.cache/agents-kit/<ver>/`; `tools/agents-kit check` |
| vendor / submodule | Strong offline/audit needs | Commit artifact/wheel or pin submodule (fallback, not default) |

> **Availability:** the `uvx`/`pip`/package-index rows above are planned install modes until v0.1.0 is tagged and published; the currently available path is the source checkout/submodule or local build documented below.

After init, commit `.agents/`, root docs, generated configs, hooks/CI integration; daily use is `agents-kit sync/check`.

## Comparison with Mainstream Projects

| Project | Distribution | Analogy to AgentsKit |
|---|---|---|
| **rulesync** | `npx rulesync init` / npm global or devDependency; `.rulesync/` in project + generated configs | Closest: project-level config generation CLI |
| **ruler** | `npx @intellectronica/ruler init/apply` or global install; `.ruler/` in project | Same: rules/MCP/skills |
| **pre-commit** | `pipx`/`uvx` installs tool; project `.pre-commit-config.yaml` pins `rev` | Tool not vendored; project pins version; CI reuses |
| **spec-kit** | `uvx --from git+... specify init` writes `.specify/` and skills into repo | Scaffolding CLI |
| **Superpowers** | Claude/Cursor plugin marketplace; OpenCode/Codex install script clones to `~/.config/opencode/superpowers` and symlinks plugin/skills; version pinned via `opencode.json` `plugin` | **Personal/agent capability pack** installed in user home, global and plugin-manager updated; does not govern project rules/MCP |

Conclusions:
- **Do not make `git clone AgentsKit` the onboarding step for projects**; source clone is the developer path.
- Superpowers-style **personal global skill install** can be an optional future `agents-kit user install`, but project-level `.agents/` must be committed for CI/multi-host/collaboration reproducibility.
- Follow rulesync/ruler/pre-commit conventions: versioned CLI + `init` writes project config + generate/check commands.

## Artifacts and Upgrades

- Releases are immutable and retained per version; rollback = revert `kit.lock` and dependency version.
- `upgrade` implements a read-only hash-based 3-way plan (`--dry-run`), strict fail-closed apply of clean plans (conflicts/unavailable packs block with zero writes), and `--write-rejects` for opt-in `.rej` candidates. Apply updates only unmodified managed files, preserves overrides, updates pack/template baselines and version metadata, never silently overwrites, and uses a durable repo-local transaction journal that rolls back changed files/deletes on caught IO/guard/interrupt failures and enables `recover --write` after process death; existing `lock.files` entries are mapped to known running-kit template targets, and non-dev `packs install` records/refreshes `lock.files` baselines for matching known template outputs (customized files stay unmanaged).
- Generated files omit kit version to avoid patch-upgrade diff noise; version lives in `kit.lock`/`status`.
- **Release notes and signing evaluation:** `.github/workflows/release.yml` verifies the tag/version, runs the full verification gate, builds `.pyz`/wheel plus `SHA256SUMS`, extracts release notes from `CHANGELOG.md` via `scripts/release_notes.py`, and publishes them with the artifacts. `SHA256SUMS` is integrity (detects corruption), not publisher authenticity; detached signatures/attestations (for example minisign/GPG/Sigstore or SLSA provenance) are evaluated as an owner decision under ADR-0044 — if adopted they belong to release automation/artifacts, never as a required third-party runtime dependency. Remote/shared packs, independent per-pack versions and pack provenance/signing remain deferred owner decisions rather than implicit scope.
- Separate personal global skills (`~/.agents/skills` or agent-home skills) from project skills; neither replaces the other.
- CLI supports `--lang en|zh-CN` / `AGENTS_KIT_LANG` (default English); docs ship English primary + Chinese mirrors.
- MCP pins ship in the kit (`packs/mcp/servers.json` schema 2: `local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`); `init` materializes `.agents/mcp.json`, a cross-platform launcher (`scripts/agents/mcp-launch.py` core plus POSIX `.sh`/Windows `.cmd` wrappers) and `.agents/mcp.local.json.example`; shim templates exist for POSIX (`agents-kit.shim.tmpl`) and Windows (`agents-kit.shim.cmd.tmpl`). The launcher embeds catalog defaults at init time (no kit version in generated files), reads `.agents/mcp.local.json` at runtime (`check` may read it read-only for leak scanning without echoing values), and is offline by default (project-local installs/offline preflight) with explicit `allow_fetch: true` network opt-in and `AGENTS_KIT_MCP_OFFLINE=1` force-offline; `check`/`status`/`doctor`/`init`/`sync` never download. `local-mcap` is project-owned: kit never copies MediaServo provider code; repos provide `scripts/agents/mcp-mcap.py` / MediaServo path or an explicit command.
- `--repo PATH` (global, before/after subcommand) targets a project root without changing installed package/lock; it differs from P-mode `--source/--target-root/--targets` and `AGENTS_KIT_DEV` (which selects the kit implementation). `-h` documents both locales.
- **Optional memory sidecar (ADR-0026/ADR-0027)**: `scripts/agents/memory-cache.py` is standalone repo tooling (Python 3.8+ stdlib `sqlite3`); `agents_kit` never imports/executes it, and its template is only embedded as an optional asset that `sync` materializes under git-ignored `.cache/agents-kit/memory/sqlite-fts5/` when `targets.json.memory` selects `sqlite-fts5`. Cache remains disposable (override `--cache-dir`/`AGENTS_KIT_MEMORY_CACHE`); cold `.agents/memorys/*.md` is canonical. Default memory backend `basic-memory` (AGPL-3.0) and alternative `reme` (Apache-2.0) are user-installed external MCP tools; no bundling/vendoring/auto-install.
- **Preset install and host adapters (ADR-0019/ADR-0021/ADR-0028/ADR-0029)**: built-in rule/skill/role/team content is authored once under `.agents/` (no duplicated content under `packs/`); release builds assemble the complete logical embedded `packs/` tree; `agents-kit packs install <profile|pack-id...>` (or `--declared` for all ids in `targets.json.packs`) copies logical pack assets into `.agents/` with conflict-safe `packs` ledger in `kit.lock` and `targets.json` updates (destination validation, ledger drift/source-freshness warnings, `status` pack health summary, override upstream diffs via `--dry-run --diff`, fail-closed conflicts, stale same-pack pruning); `sync`/`check` render and drift-check OpenCode v2 agents, CodeBuddy `.md` rules (`paths:` frontmatter)/skills/agents, Qoder rules/skills/agents and root AGENTS marker regions; stale generated outputs require `sync --prune`.
- **Implemented local packaging (ADR-0012/ADR-0029/ADR-0030)**: `scripts/build_release.py` / `scripts/build-release.sh|.cmd` build a self-contained `.pyz` embedding the assembled logical `packs/` tree and `templates/` as `agents_kit/_assets`; `setup.py` embeds the same assembled assets into wheels; `MANIFEST.in` includes `.agents/{rules,skills,agents,teams}`/`packs/`/`templates/` for sdist→wheel parity; asset assembly fails closed on corrupt index/missing source/symlink assets and preserves executable modes; `agents_kit/resources.py` resolves `AGENTS_KIT_ASSETS` → package resources → checkout (mapping only indexed logical pack content to `.agents/` in the authoring checkout). `agents-kit dev install-cache <artifact>` validates the filename and requires a sibling `SHA256SUMS` entry (unless `--allow-unverified` for local dev) and atomically populates `~/.cache/agents-kit/<version>/`. Release artifact preparation is automated in `.github/workflows/release.yml` for the GitHub mirror (canonical Gitee Release upload remains manual/equivalent pipeline); public feed publication requires owner authorization and `lock.files` tracking for templates not created/matched by the kit remains future work (upgrade plan/apply/opt-in rejects including mapped template targets, durable transaction journal/crash recovery and `packs install` matching-template recording are implemented).

## Requirements and Installation and Acquisition Guide

- **Runtime**: Python 3.8+ only; no third-party runtime dependencies.
- **Python version pin (dev)**: `.python-version` is `3.8.19` for pyenv/pyenv-win; `pyenv local 3.8.19` (or venv/uv) selects it. Wrappers/shims honor `AGENTS_KIT_PYTHON` first and fail with exit 2 if the interpreter is older than 3.8. `scripts/verify.sh`/`.cmd`, `scripts/build-release.sh`/`.cmd` and `scripts/install-hooks.cmd` provide cross-platform shortcuts.
- **Platforms**: Linux, macOS and Windows. The CLI core is pure Python; POSIX shells use the `.sh` wrappers and Windows uses the `.cmd` wrappers (both delegate to a shared cross-platform Python launcher/core). On Windows use `py -3` or `python` wherever the examples show `python3`; use `scripts\agents-kit.cmd` instead of `scripts/agents-kit`.
- **Optional MCP dependencies** (only when the matching server is enabled and launched): `node`/`npx` for npm-based servers, `pixi` for Serena, Chromium/Playwright browser for `local-playwright`, Python 3 plus a project-owned provider for `local-mcap`. The launcher is offline by default (project-local setup installs or offline preflight/`npx --offline`/`pixi --as-is`); network fetch/install requires explicit `allow_fetch: true` (global/per-server in `.agents/mcp.json` or `.agents/mcp.local.json`), and `AGENTS_KIT_MCP_OFFLINE=1` forces offline. `doctor` and `mcp list` report availability/fetch mode but never install or download anything themselves.
- **Target repo**: the `--repo` path must already exist and be a directory.

### Run Directly from the Checkout (available today)

`git clone` only downloads source files; it does not register a global command. To run AgentsKit today, three things matter:

1. **How Python finds the code**: `python3 -m agents_kit` works only when your current directory is the checkout root, or when the checkout root is on `PYTHONPATH`. The checkout must stay complete: v0.1.0 reads `packs/` (thin catalog/MCP catalog/templates), `templates/` (launcher/shim templates) and `.agents/{rules,skills,agents,teams}` (single-source built-in pack content resolved through `packs/index.json`) relative to the checkout root, so do **not** copy only `agents_kit/`.
2. **The self-locating wrappers**: `scripts/agents-kit` (POSIX) and `scripts\agents-kit.cmd` (Windows) compute the checkout root from their own path, add it to `PYTHONPATH`, and then run `python -m agents_kit "$@"`. They work from any working directory, so you can call them by absolute path without installing anything. `scripts/dev.py` does the same via `sys.executable`.
3. **Which project is operated on**: `--repo PATH` selects the **target project** (default: current working directory). It does not locate the AgentsKit implementation. “Where AgentsKit lives” and “which project to modify” are independent choices.

Initial self-test right after cloning:

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git ~/tools/AgentsKit
cd ~/tools/AgentsKit
python3 -m agents_kit --version
python3 -m agents_kit --help
python3 -m agents_kit --lang zh-CN --help
python3 -m unittest discover -s tests
```

Equivalent entrypoints:

```bash
# POSIX self-locating wrapper (works from any cwd, forwards all args)
~/tools/AgentsKit/scripts/agents-kit --version

# Windows cmd/PowerShell
C:\tools\AgentsKit\scripts\agents-kit.cmd --version

# Developer helper: sets PYTHONPATH to this checkout and runs python -m agents_kit
python3 ~/tools/AgentsKit/scripts/dev.py --repo /path/to/project mcp status --json
# Windows:
py -3 C:\tools\AgentsKit\scripts\dev.py --repo C:\path\to\project mcp status --json
```

From another directory/project, either use the wrapper by path or set `PYTHONPATH`:

```bash
# Wrapper from anywhere
~/tools/AgentsKit/scripts/agents-kit --repo /path/to/project check --json

# Or from inside the target project: set PYTHONPATH to the checkout and rely on cwd/--repo
cd /path/to/project
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . check --json
```

Windows examples use `py -3` when the Python launcher is installed; if only `python` is available on PATH, substitute `python` (both are Python 3.8+). All CLI subcommands, flags, exit codes and JSON output are identical on Windows.

Optional editable install from the checkout exposes the `agents-kit` console script while still reading that checkout’s `packs/`, `templates/` and `.agents/` single-source pack content:

```bash
python3 -m pip install -e ~/tools/AgentsKit
agents-kit --repo /path/to/project check --json
```

### Where to Clone AgentsKit (recommendation)

| Placement | Recommended for | Example invocation | Pros / caveats |
|---|---|---|---|
| **Shared external checkout (default recommendation)** | One developer using AgentsKit across multiple local repos; developing AgentsKit itself | `~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project check --json` | One clone, no project git pollution, easy `git pull`; each machine/CI needs its own clone/checkout step; path is per-machine |
| **Git submodule inside the target repo** | Team projects and CI needing reproducibility/pinning per project | `python3 tools/AgentsKit/scripts/dev.py --repo . check --json` (or `tools/AgentsKit/scripts/agents-kit --repo . ...`) | Pins an exact AgentsKit commit in the project history and works for every clone/CI; requires `git submodule update --init --recursive` and explicit submodule bumps |
| **Vendored snapshot copy** | Air-gapped/audit snapshots where submodules are not possible | copy the **entire** repo to `tools/AgentsKit` (omit `.git`), invoke via `scripts/dev.py`/wrapper | Simple offline copy, but updates are manual and easy to drift; prefer submodule when git is available |
| **Editable install** | Developer convenience on one machine | `python3 -m pip install -e ~/tools/AgentsKit`, then `agents-kit ...` | Gives a stable `agents-kit` command, but still requires the checkout to remain at its path; not a substitute for release packaging |
| **Local wheel / pyz artifacts** | Offline/CI distribution | `scripts/build_release.py` or `python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .`; install/copy into cache | Self-contained: embeds the assembled logical `packs/` tree + `templates/` as package `_assets`; public package index/uvx/Gitee release upload is still future work |

Avoid these placements:

- **Do not clone a raw (non-submodule) AgentsKit nested at the target repo root** like `my-project/AgentsKit`: it creates a nested `.git` that is easy to commit/ignore by accident. Use a sibling directory or a proper submodule.
- **Do not clone inside the target repo’s `.agents/` directory**: `.agents/` is the target project’s canonical governance tree, not a tool installation directory. A submodule at `tools/AgentsKit` or `3rdparty/AgentsKit` is fine because the target’s `.agents/` stays at the target root.
- **Do not copy only `agents_kit/`** into another location: the MCP catalog (`packs/mcp/servers.json`), templates (`templates/`) and `.agents/` single-source pack content must sit next to it.

### Step-by-Step: From a Fresh Clone to a Project

**Option A — Shared external checkout (recommended day-to-day):**

```bash
# 1. Clone once into a tools directory outside your business repositories
mkdir -p ~/tools
git clone https://gitee.com/chengxuewen/AgentsKit.git ~/tools/AgentsKit

# 2. Self-test the checkout
cd ~/tools/AgentsKit
python3 -m agents_kit --version
python3 -m unittest discover -s tests

# 3. Create/prepare the target project directory (it must exist for --repo)
mkdir -p ~/work/my-project

# 4. Run from anywhere via the self-locating wrapper; nothing is installed globally
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project init --mcp
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project sync
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project check --json
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project mcp list --json

# 5. Later daily use / config changes
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project mcp disable local-playwright
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project sync --dry-run --diff
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project sync
~/tools/AgentsKit/scripts/agents-kit --repo ~/work/my-project check --json
```

Windows equivalent (cmd/PowerShell):

```bat
git clone https://gitee.com/chengxuewen/AgentsKit.git C:\tools\AgentsKit
cd /d C:\tools\AgentsKit
py -3 -m agents_kit --version
mkdir C:\work\my-project
C:\tools\AgentsKit\scripts\agents-kit.cmd --repo C:\work\my-project init --mcp
C:\tools\AgentsKit\scripts\agents-kit.cmd --repo C:\work\my-project sync
C:\tools\AgentsKit\scripts\agents-kit.cmd --repo C:\work\my-project check --json
```

Or, from inside the target project using `PYTHONPATH` + `python3 -m agents_kit`:

```bash
cd ~/work/my-project
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . init --mcp
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . sync
PYTHONPATH=~/tools/AgentsKit python3 -m agents_kit --repo . check --json
```

**Option B — Git submodule inside the target repo (recommended for team/CI reproducibility):**

```bash
cd ~/work/my-project

# Add AgentsKit as a submodule under tools/ (or 3rdparty/) -- not under .agents/
git submodule add https://gitee.com/chengxuewen/AgentsKit.git tools/AgentsKit
git submodule update --init --recursive

# scripts/dev.py locates its own checkout root and adds it to PYTHONPATH
python3 tools/AgentsKit/scripts/dev.py --repo . init --mcp
python3 tools/AgentsKit/scripts/dev.py --repo . sync
python3 tools/AgentsKit/scripts/dev.py --repo . check --json

# Daily use (POSIX / Windows)
tools/AgentsKit/scripts/agents-kit --repo . check --json
tools\AgentsKit\scripts\agents-kit.cmd --repo . check --json
```

Teammates and CI using the submodule must check it out and pin updates explicitly:

```bash
git clone <target-project-url>
cd <target-project>
git submodule update --init --recursive
python3 tools/AgentsKit/scripts/dev.py --repo . check --json

# Update the pinned AgentsKit commit later:
git -C tools/AgentsKit pull
git add tools/AgentsKit
git commit -m "chore(agents): bump AgentsKit"
```

**Project-local `tools/AgentsKit` and environment-variable options:**

Putting AgentsKit under the target repo as `tools/AgentsKit` works. Prefer a **Git submodule** (as above) when it should be committed/pinned; a plain full-repo copy without `.git` is acceptable for an offline snapshot, but do not leave an unmanaged nested `.git` clone inside the target repo.

```bash
# No environment variable needed when calling the wrapper directly from the target repo
tools/AgentsKit/scripts/agents-kit --repo . check --json
python3 tools/AgentsKit/scripts/dev.py --repo . sync

# Or point PYTHONPATH at the in-repo checkout and use python -m agents_kit
PYTHONPATH="$PWD/tools/AgentsKit" python3 -m agents_kit --repo . check --json

# Shell/CI variable of your own (optional convenience)
export AGENTSKIT_DIR="$PWD/tools/AgentsKit"
"$AGENTSKIT_DIR/scripts/agents-kit" --repo . check --json
```

`AGENTS_KIT_DEV` is the AgentsKit-specific variable consumed by the project shim (`tools/agents-kit`):

```bash
cp tools/AgentsKit/templates/agents-kit.shim.tmpl tools/agents-kit
chmod +x tools/agents-kit
export AGENTS_KIT_DEV="$PWD/tools/AgentsKit"   # shim runs this checkout via PYTHONPATH
tools/agents-kit check --json                  # shim auto-adds --repo <project-root>
```

Windows PowerShell:

```powershell
$env:AGENTS_KIT_DEV = "$PWD\tools\AgentsKit"
.\tools\agents-kit.cmd check --json
```

Important: `AGENTS_KIT_DEV` only selects which implementation the shim/CLI dev identity uses; it does **not** replace `PYTHONPATH` for a bare `python3 -m agents_kit` invocation, and it does not select the target project (`--repo` does). If CI sets `AGENTS_KIT_FORBID_DEV=1`, do not rely on `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN`/`--kit-bin`; call `tools/AgentsKit/scripts/dev.py --repo . ...` or the wrapper directly instead.

What ends up inside the **target project** after `init` + `sync` (independent of how AgentsKit is cloned):

```text
<target>/.agents/targets.json          # schema 3 project declarations
<target>/.agents/mcp.json              # schema 2 MCP selection
<target>/.agents/mcp.local.json.example
<target>/scripts/agents/mcp-launch.py  # cross-platform launcher core
<target>/scripts/agents/mcp-launch.sh  # POSIX wrapper
<target>/scripts/agents/mcp-launch.cmd # Windows wrapper
<target>/.mcp.json                    # generated by sync
<target>/.opencode/opencode.json      # generated mcp block by sync
```

If you later add the project shim (not yet created automatically by `init`), copy `templates/agents-kit.shim.tmpl` → `<target>/tools/agents-kit` (Windows: `agents-kit.shim.cmd.tmpl` → `tools\agents-kit.cmd`) and point it at the checkout: `AGENTS_KIT_DEV=~/tools/AgentsKit tools/agents-kit check --json` or, with the submodule, `AGENTS_KIT_DEV="$PWD/tools/AgentsKit" tools/agents-kit check --json`. Direct wrappers (`scripts/agents-kit`, `scripts/dev.py`) do **not** need `AGENTS_KIT_DEV`; `AGENTS_KIT_FORBID_DEV=1` only refuses shim/env-based dev overrides.

### Wheel / pyz / Offline Install / pip / uvx

**Self-contained local artifact build (implemented):**

```bash
# Builds dist/agents-kit-0.1.0.pyz embedding agents_kit/_assets/{packs,templates} + SHA256SUMS
python3 scripts/build_release.py --version 0.1.0 --out dist
# Cross-platform wrapper (honors AGENTS_KIT_PYTHON)
./scripts/build-release.sh --version 0.1.0 --out dist
scripts\build-release.cmd --version 0.1.0 --out dist

# Install local artifact into cache (~/.cache/agents-kit/<version>/, or AGENTS_KIT_CACHE)
python3 -m agents_kit dev install-cache dist/agents-kit-0.1.0.pyz

# Build a self-contained wheel (setup.py embeds packs/ + templates/ as package data)
python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
```

Behavior:
- The `.pyz` and wheel embed the assembled logical `packs/` tree + `templates/` as `agents_kit/_assets/...`; `agents_kit/resources.py` resolves `AGENTS_KIT_ASSETS` override → package resources → checkout fallback (mapping logical `packs/{rules,skills,agents,teams}/...` to `.agents/` in the authoring checkout), so **init/sync/check/mcp work outside the checkout**.
- `AGENTS_KIT_MCP_CATALOG` remains a specific catalog path override; `AGENTS_KIT_ASSETS` overrides the whole asset root.
- `dev install-cache` validates the filename/version and requires a sibling `SHA256SUMS` entry (use `--allow-unverified` for local dev), writes atomically and is idempotent.
- No public index release/Gitee upload yet; upgrade dry-run/apply/opt-in rejects are available locally; publish your local `.pyz`/wheel + `SHA256SUMS` to your internal feed/cache when ready.

### Project Shim, `kit.lock` and Cache

The distribution protocol is documented in [PROTOCOL.md](../PROTOCOL.md). Current state:

- The shim templates live at `templates/agents-kit.shim.tmpl` (POSIX) and `templates/agents-kit.shim.cmd.tmpl` (Windows). Its resolution order is:
  1. `AGENTS_KIT_DEV` (run `-m agents_kit` with checkout on `PYTHONPATH`)
  2. `AGENTS_KIT_BIN` (exec explicit executable/artifact; `.py`/`.pyz` run via Python)
  3. `AGENTS_KIT_CACHE` (default `~/.cache/agents-kit`; `%USERPROFILE%\.cache\agents-kit` on Windows) `<version>/agents-kit-<version>.pyz` read from `.agents/kit.lock`
  4. installed `agents-kit`
  5. clear error with install/cache hint (exit 2, no auto-download)
- `AGENTS_KIT_FORBID_DEV=1` makes the shim refuse `AGENTS_KIT_DEV`/`AGENTS_KIT_BIN` overrides with exit 2.
- **Not done by current `init`**: it does not copy the shim to `tools/agents-kit` and does not write `.agents/kit.lock`. You can copy the template manually for development testing.
- `.agents/kit.lock` schema is defined and read by `status`/`doctor`; `packs install` (non-dev mode) writes/updates its `packs` ledger and records/refreshes `lock.files` baselines for matching known kit template outputs; `upgrade` plans/applies pack/version changes and mapped `lock.files` template targets, and writes opt-in reject candidates. `init` does not create `kit.lock`, and dev mode never modifies it.

### How Target Projects Can Depend on AgentsKit

| Approach | Available now? | How |
|---|---|---|
| Run from checkout against a project | ✅ Yes | `PYTHONPATH=/path/to/AgentsKit python3 -m agents_kit --repo /path/to/project ...` or `./scripts/agents-kit --repo ...` |
| Pin checkout in CI | ✅ Yes | Clone/fetch AgentsKit at a commit (or submodule) and call it with `PYTHONPATH`/`scripts/agents-kit`; set `AGENTS_KIT_FORBID_DEV=1` when not using dev overrides |
| Project shim | ⚠️ Template only | POSIX: copy `templates/agents-kit.shim.tmpl` → `tools/agents-kit`, `chmod +x`; Windows: copy `templates/agents-kit.shim.cmd.tmpl` → `tools\agents-kit.cmd`; set `AGENTS_KIT_DEV=/path/to/AgentsKit` |
| Pinned package dependency | 🔜 Planned | `pip install agents-kit==<version>` from an index/wheel after release packaging is completed |
| One-off `uvx` | 🔜 Planned | `uvx --from "git+https://...#vX.Y.Z" agents-kit ...` after packaging/release is ready |
| Cache + `kit.lock` | ⚠️ Partial | `dev install-cache <artifact>` installs into `~/.cache/agents-kit/<version>/` (or `AGENTS_KIT_CACHE`); shim uses `kit.lock` version when the cached `.pyz` exists; `packs install` writes the `packs` ledger and matching template `files` baselines in `kit.lock`; upgrade plan/apply/opt-in rejects implemented (packs + mapped `lock.files` templates); unmatched/custom template files stay unmanaged |
