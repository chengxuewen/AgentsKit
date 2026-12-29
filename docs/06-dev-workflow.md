# 06 · Development Loop and Overriding Installed Projects

English | [简体中文](zh-CN/06-dev-workflow.md)

## Resolution Priority (runner contract)

All project entrypoints (shim / `tools/agents-kit` / CLI) resolve in order:

1. `--kit-bin <path>` / `AGENTS_KIT_BIN`
2. `AGENTS_KIT_DEV=<checkout>` (refused with exit 2 when `AGENTS_KIT_FORBID_DEV=1`)
3. Project vendor/cache: `tools/vendor/`, `~/.cache/agents-kit/<version>/`
4. Installed `agents-kit` package (pixi/venv/uvx/pip)
5. Missing → error with install/cache hint (pre-commit never auto-downloads)

Dev mode prints to stderr: `[agents-kit DEV] <version> (<path>) dirty=<bool>`; `status --json` reports `tool.source="dev"`, `tool.dirty`.

## Local Development Loop

```bash
git clone https://gitee.com/chengxuewen/AgentsKit.git
cd AgentsKit
python3 -m agents_kit --version
python3 -m unittest discover -s tests   # full sequential suite
python3 scripts/run_tests.py            # same modules, parallel workers (faster local feedback)

# Source CLI against any onboarded project (global --repo)
python3 -m agents_kit --repo /path/to/project check --json
python3 -m agents_kit --repo /path/to/project status
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project mcp list --json
python3 -m agents_kit mcp status --json --repo /path/to/project

# MCP iteration loop
python3 -m agents_kit --repo /path/to/project mcp disable local-playwright
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit --repo /path/to/project sync
python3 -m agents_kit --repo /path/to/project check --json
```

`--repo PATH` accepts absolute or relative paths, must be an existing directory, and may appear before or after the subcommand; invalid paths exit 2. It selects the project operated on and is distinct from `sync`/`check` `--source/--target-root/--targets` (P-mode source/target/config path overrides) and from `AGENTS_KIT_DEV` (which AgentsKit implementation runs). `-h`/`--help` (and `mcp --help`, `mcp enable --help`) document this in English and zh-CN. `mcp enable/disable` only edits `<repo>/.agents/mcp.json`; generated `.mcp.json`/opencode `mcp` change only via `sync`. `.agents/mcp.local.json` stays untracked and is read at runtime by the launcher core `scripts/agents/mcp-launch.py` (via platform `.sh`/`.cmd` wrappers) and read-only by `check` for leak scanning (never echoed); `sync`/renderers/`mcp list`/`status`/`doctor` never read it; `local-mcap` needs a project provider or explicit command. Linux/macOS/Windows are supported: use `py -3`/`python` and `scripts\agents-kit.cmd` on Windows; generated launcher wrappers are platform-specific, so run `sync` on the current OS.

## Overriding Installed Versions

- **Without modifying project lock or replacing the installed package**: `--repo` + `python3 -m agents_kit` from the AgentsKit checkout, or `AGENTS_KIT_DEV=<checkout>` for the shim.
- End-to-end test project shim/pre-commit:

```bash
cd /path/to/project
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --json
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --staged --json   # staged Git index snapshot
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit sync --dry-run --diff
```

- Prefer temporary copy/worktree for write tests:

```bash
git -C /path/to/project worktree add /tmp/proj-test HEAD
python3 -m agents_kit --repo /tmp/proj-test sync
git -C /tmp/proj-test diff
```

## Remote Host Testing

```bash
rsync -a --delete --exclude .git --exclude __pycache__ \
  ./ 10.144.0.18-MSRTC-Ubuntu20-esxi:/tmp/AgentsKit-dev/
ssh 10.144.0.18-MSRTC-Ubuntu20-esxi \
  'cd /home/maxsense/Documents/ms_rtc && \
   PYTHONPATH=/tmp/AgentsKit-dev python3 -m agents_kit \
     --repo /home/maxsense/Documents/ms_rtc check --json'
```

Or push a branch/tag and use `uvx --from git+...@<commit>`; a `scripts/dev.py remote` helper may follow.

## Pre-release RC Verification

```bash
python3 scripts/build_release.py --version 0.2.0rc1
cp -a /path/to/project /tmp/project-rc
# upgrade dry-run/apply/--write-rejects are available (non-dev needed for writes); validate with the current checkout/RC CLI:
# interrupted writes: python3 -m agents_kit --repo /tmp/project-rc recover --write
PYTHONPATH=$PWD python3 -m agents_kit --repo /tmp/project-rc sync
PYTHONPATH=$PWD python3 -m agents_kit --repo /tmp/project-rc check --json
# Optional local cache install for shim tests:
python3 -m agents_kit dev install-cache dist/agents-kit-0.2.0rc1.pyz
```

## Commit Checks and Self-Governance

- Python version: `.python-version` pins `3.8.19` for `pyenv`/`pyenv-win`; use `pyenv local 3.8.19` or a venv/uv environment. Wrappers/shims select `AGENTS_KIT_PYTHON` first (when set), else `python3`/`python` (Windows `py -3`), and fail with exit 2 unless Python >=3.8. `./scripts/verify.sh` (Windows `scripts\verify.cmd`) runs check + doc links + full tests via `scripts/run_tests.py` (parallel module execution; `--jobs 1` is sequential); `scripts/build-release.sh|.cmd` builds the self-contained pyz.
- Install local hooks once per clone: `./scripts/install-hooks.sh` (sets `core.hooksPath=.githooks`). `.githooks/commit-msg` validates via `python3 scripts/commit-lint.py --message-file "$1"`; `.githooks/pre-commit` runs `agents-kit check --staged` (staged Git index snapshot), relative Markdown link checks and the full unittest suite. `.github/workflows/ci.yml` runs the same checks plus commit-range lint (`scripts/commit-lint.py --range`) on Ubuntu/macOS/Windows × Python 3.8/3.12 with `AGENTS_KIT_FORBID_DEV=1`.
- Rules and sources: [docs/commit-conventions.md](commit-conventions.md) / [zh-CN](zh-CN/commit-conventions.md). Format `<type>(<scope>): <subject>`; allowed types `feat/fix/docs/refactor/test/chore/build/ci/perf/revert/style`; English lowercase imperative subject <= 72 chars, no trailing period; body explains what/why and actual validation (required by default per `.commitlint.json`); footers `BREAKING CHANGE:`/`Refs:`/`Closes:` etc.; one logical change per commit; never bypass hooks with `--no-verify`.
- This repository dogfoods `.agents/` (targets, MCP config, rules, skills, roles, memorys) with `AGENTS.md` as hub; generated MCP files, OpenCode v2 role cards, root AGENTS marker regions (`agents-skills`/`agents-memory`/`agents-mcp`) and stale detection come from `sync`/`check` (use `sync --prune` for removed sources). `packs install` materializes built-in presets into a project `.agents/`; this repository authors and self-hosts the full pack capability set once under `.agents/` with a tracked `.agents/kit.lock` and zero recorded overrides: project-specific rules live in `.agents/rules/agentskit/*`, built-in content is 17 rule packs / 58 skills (8 workflow entries + 50 specialists) / 27 roles / 10 teams in `.agents/` (memory templates remain seeds in `packs/memorys/`), and `packs/` is a thin catalog/profiles/templates/metadata layer with no duplicated content. Release builds assemble the logical embedded `packs/` tree from `.agents/`; refresh ledger/metadata with `packs install --declared`; `status --json.lock.packs_health` reports clean/stale/modified/missing/overridden/override_source_updated/source_unavailable health, and the self-host test enforces clean health, full capability availability and no duplicate pack content (ADR-0024/ADR-0028/ADR-0029/ADR-0030). Explicit multi-level workspaces use `.agents/workspace.json` with `workspace init/adopt/lock/upgrade/promote-memory/list/validate/check/sync` (ADR-0020/ADR-0040/ADR-0041/ADR-0042). Guarded writes use the durable transaction journal under `.cache/agents-kit/transaction/`; inspect/restore an interrupted write with `agents-kit recover [--write]` (ADR-0043). See [AGENTS.md](../AGENTS.md), [ADR-0006](adr/0006-commit-conventions-and-self-governance.md), [ADR-0019](adr/0019-packs-install-and-multihost-adapters.md) and [ADR-0020](adr/0020-multi-workspace-manifest.md).

## External Ecosystem Scan (Periodic Self-Improvement)

Analyze external skill/agent repositories with the deterministic helper, then use the `ecosystem-scan` skill to triage and implement approved improvements:

```bash
./scripts/ecosystem-scan.sh                      # one-click watchlist scan (.agents/ecosystem-sources.json)
python3 scripts/ecosystem_scan.py --strict       # periodic alert mode: exit 1 on failures/high risk/license review
python3 scripts/ecosystem_scan.py --offline      # cached/local-only scan
python3 scripts/ecosystem_scan.py --source ../some-skills --offline
python3 scripts/ecosystem_scan.py --generated-at 2026-01-01T00:00:00Z  # reproducible timestamp/LF reports
```

Reports default to `<cache-dir>/latest.json` and `.md` (default `.cache/agents-kit/ecosystem-scan`, git-ignored). The script clones/fetches git URLs only into `.cache/agents-kit/ecosystem-scan/repos/`, never executes fetched code, and inventories revision/license/plugin signals/skills/agents/teams/rules/commands/scripts/docs/risk patterns/skill overlap against this repository's catalog and router aliases. It is repo tooling, not an `agents_kit` CLI subcommand; no daemon or core network access is added. Schedule it externally (cron/CI/host automation) and run an agent session with `ecosystem-scan` to turn the report into reviewed `.agents/`/profiles/targets/lock/docs/ADR/tests changes; use `repo-audit`/`doc-audit` only for post-change internal audits and `research`/`adjudication-walkthrough` for deep or owner-level decisions. See ADR-0035.
## Guardrails

1. Dev never writes `.agents/kit.lock`; non-dev `packs install` writes the `packs` ledger and matching template `lock.files` baselines, while `upgrade` plans/applies pack/version changes and mapped `lock.files` template targets (dev mode is dry-run only; apply requires a released non-dev artifact).
2. Generated files never embed kit version.
3. CI/prod pre-commit sets `AGENTS_KIT_FORBID_DEV=1`; dev/bin overrides exit 2.
4. `sync` supports `--dry-run --diff`; dirty-worktree `--force` gating is planned (not implemented).
5. Guards (canonical tree, symlinks, forbidden_paths) apply in dev mode too.
6. Use read-only `check/status` on real repos; test writes in worktree/copy first.
7. If dev CLI schema is newer than project lock, report migration requirement rather than writing incompatible output.

## Release Process

- Branch development → fixtures + read-only/real-copy verification → merge main.
- Pre-release gate: `./scripts/verify.sh` (or `verify.cmd`), self `agents-kit --repo . check --json`, doc link/parity/style gate, and `upgrade --dry-run --json` clean.
- Release notes are extracted from the matching `CHANGELOG.md` section by `python3 scripts/release_notes.py --version X.Y.Z`; the release workflow uses the same script and fails if the section is missing.
- Tag `vX.Y.Z` (must match `agents_kit.__version__`) → CI matrix (Python 3.8/3.12) + packaged-artifact smoke job → `.github/workflows/release.yml` builds `.pyz` + wheel + full `SHA256SUMS`, then publishes a GitHub Release when running on the GitHub mirror; for the canonical Gitee Release, upload the same `dist/` artifacts manually or via an equivalent Gitee pipeline.
- CI hosting note: `.github/workflows/*.yml` runs when the repository is mirrored to GitHub (or pushed to a GitHub remote); a Gitee-only remote does not execute GitHub Actions, so keep a mirror/Gitee Go pipeline wired to the same `./scripts/verify.sh` commands.
- Artifacts are immutable; fixes get a new patch version.
- Update `CHANGELOG.md`, release notes and protocol (if contract changed); keep English + Chinese docs in sync. Do not tag, push or publish without explicit owner approval.
