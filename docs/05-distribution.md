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
- `upgrade` (planned; not implemented yet — current CLI exits 2) will update only kit-managed files whose current hash equals the old lock hash; conflicts report/`.rej`, never silent overwrite.
- Generated files omit kit version to avoid patch-upgrade diff noise; version lives in `kit.lock`/`status`.
- Separate personal global skills (`~/.agents/skills` or agent-home skills) from project skills; neither replaces the other.
- CLI supports `--lang en|zh-CN` / `AGENTS_KIT_LANG` (default English); docs ship English primary + Chinese mirrors.
- MCP pins ship in the kit (`packs/mcp/servers.json` schema 2: `local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`); `init` materializes `.agents/mcp.json`, a cross-platform launcher (`scripts/agents/mcp-launch.py` core plus POSIX `.sh`/Windows `.cmd` wrappers) and `.agents/mcp.local.json.example`; shim templates exist for POSIX (`agents-kit.shim.tmpl`) and Windows (`agents-kit.shim.cmd.tmpl`). The launcher embeds catalog defaults at init time (no kit version in generated files), reads `.agents/mcp.local.json` at runtime (`check` may read it read-only for leak scanning without echoing values), and allows pinned npm/pixi fetch/install by default with explicit `allow_fetch: false` / `AGENTS_KIT_MCP_OFFLINE=1` offline opt-out (ADR-0031); `check`/`status`/`doctor`/`init`/`sync` never download. `local-mcap` is project-owned: kit never copies MediaServo provider code; repos provide `scripts/agents/mcp-mcap.py` / MediaServo path or an explicit command.
- `--repo PATH` (global, before/after subcommand) targets a project root without changing installed package/lock; it differs from P-mode `--source/--target-root/--targets` and `AGENTS_KIT_DEV` (which selects the kit implementation). `-h` documents both locales.
- **Optional memory sidecar (ADR-0026/ADR-0027)**: `scripts/agents/memory-cache.py` is standalone repo tooling (Python 3.8+ stdlib `sqlite3`); `agents_kit` never imports/executes it, and its template is only embedded as an optional asset that `sync` materializes under git-ignored `.cache/agents-kit/memory/sqlite-fts5/` when `targets.json.memory` selects `sqlite-fts5`. Cache remains disposable (override `--cache-dir`/`AGENTS_KIT_MEMORY_CACHE`); cold `.agents/memorys/*.md` is canonical. Default memory backend `basic-memory` (AGPL-3.0) and alternative `reme` (Apache-2.0) are user-installed external MCP tools; no bundling/vendoring/auto-install.
- **Preset install and host adapters (ADR-0019/ADR-0021/ADR-0028/ADR-0029)**: built-in rule/skill/role/team content is authored once under `.agents/` (no duplicated content under `packs/`); release builds assemble the complete logical embedded `packs/` tree; `agents-kit packs install <profile|pack-id...>` (or `--declared` for all ids in `targets.json.packs`) copies logical pack assets into `.agents/` with conflict-safe `packs` ledger in `kit.lock` and `targets.json` updates (destination validation, ledger drift/source-freshness warnings, `status` pack health summary, override upstream diffs via `--dry-run --diff`, fail-closed conflicts, stale same-pack pruning); `sync`/`check` render and drift-check OpenCode v2 agents, CodeBuddy `.md` rules (`paths:` frontmatter)/skills/agents, Qoder rules/skills/agents and root AGENTS marker regions; stale generated outputs require `sync --prune`.
- **Implemented local packaging (ADR-0012/ADR-0029/ADR-0030)**: `scripts/build_release.py` / `scripts/build-release.sh|.cmd` build a self-contained `.pyz` embedding the assembled logical `packs/` tree and `templates/` as `agents_kit/_assets`; `setup.py` embeds the same assembled assets into wheels; `MANIFEST.in` includes `.agents/{rules,skills,agents,teams}`/`packs/`/`templates/` for sdist→wheel parity; asset assembly fails closed on corrupt index/missing source/symlink assets and preserves executable modes; `agents_kit/resources.py` resolves `AGENTS_KIT_ASSETS` → package resources → checkout (mapping only indexed logical pack content to `.agents/` in the authoring checkout). `agents-kit dev install-cache <artifact>` validates the filename and requires a sibling `SHA256SUMS` entry (unless `--allow-unverified` for local dev) and atomically populates `~/.cache/agents-kit/<version>/`. Public release feed uploads, `upgrade` and `kit.lock` three-way merge remain future work.
