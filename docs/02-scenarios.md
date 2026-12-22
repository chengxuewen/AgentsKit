# 02 · Usage Scenarios

English | [简体中文](zh-CN/02-scenarios.md)

## Scenario 1: New Project Bootstrap

**Pain**: starting a new repo means copying `.agents/`, targets, generator scripts and pre-commit from ModuKit / OpenDIADS / PolyOrch, often missing files or copying stale scripts.

**Flow**:

```bash
agents-kit init --languages rust,shell --hosts opencode,project
# or choose MCP servers explicitly: --mcp all | --mcp none | --mcp local-playwright,local-mcap
agents-kit mcp list --json
agents-kit sync
agents-kit check
```

Result:
- `.agents/` (`targets.json` schema 3, `kit.lock`, rules/skills/roles/memory templates/MCP declarations)
- `AGENTS.md`, `SKILL.md`, `CONSTRAINTS.md`
- `.agents/mcp.json` schema 2 with explicit four built-ins (`local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`; codegraph/serena enabled by default)
- `scripts/agents/mcp-launch.py` cross-platform launcher core plus `mcp-launch.sh` (POSIX) and `mcp-launch.cmd` (Windows) wrappers
- `.mcp.json`, `.opencode/opencode.json` MCP generated config
- Optional pre-commit/CI integration instructions

### Scenario 1.1: Manage MCP Selection

```bash
agents-kit mcp status --json                         # enablement, sources, deps, generated consistency
agents-kit mcp disable local-playwright              # edits only <repo>/.agents/mcp.json
agents-kit sync --dry-run --diff                     # preview generated .mcp.json + opencode mcp
agents-kit sync && agents-kit check --json           # render and validate the mcp gate
agents-kit mcp enable local-mcap                     # requires provider or explicit command; check reports error until provided
```

Rules: built-in pins live in `packs/mcp/servers.json` schema 2; project overrides in `.agents/mcp.json` (catalog defaults < project < parent P-mode override); `.agents/mcp.local.json` is read at launcher runtime and read-only by `check` for leak scanning (never echoed), and never rendered; `sync`/renderers/`mcp list`/`status`/`doctor` never read it; legacy schema 1 `mcpServers` is reported by `status`/`adopt --check` and migrated by `adopt --write`. `local-mcap` requires a project provider such as `scripts/agents/mcp-mcap.py` or MediaServo path (or an explicit `command`); kit does not copy MediaServo code or auto-install tools.

## Scenario 2: Distributing Skill / Rule / Role Updates

**Pain**: one rule fix must be repeated across 6 repos; skill sets diverge over time.

**Flow**:

1. Developers update skills/rules under `packs/` in AgentsKit, test and release `vX.Y.Z`.
2. New projects select presets with `agents-kit packs install minimal` (or specific pack ids / `--only`); existing projects update via `upgrade` (3-way merge still WIP) and run:

```bash
agents-kit upgrade --to X.Y.Z --dry-run
agents-kit upgrade --to X.Y.Z
agents-kit sync
agents-kit check
```

- Unmodified kit-managed files update automatically; project-customized files are preserved; conflicts are explicit.
- Generated changes and `kit.lock` are committed together for review/rollback.

## Scenario 3: Adopting Existing Repos

**Pain**: ModuKit uses `scripts/agents/agent-targets.json`; OpenDIADS/PolyOrch use `.agents/agents/targets.json`; MSRCS/OmniLet use `scripts/agent-targets.json`; MediaServo/ms_rtc use `.agents/targets.json`; schemas differ (`targets[]` vs `hosts[]`).

**Flow**:

```bash
agents-kit adopt --check        # read-only report: legacy path, schema diff, migratable files
agents-kit adopt --write        # migrate to .agents/targets.json + hosts[]
agents-kit sync
agents-kit check
```

Principles: read-only comparison first, no touching business files; one repo at a time; legacy paths readable but canonical target is `.agents/targets.json` + `hosts[]`.

## Scenario 4: Daily Development and CI Gates

```bash
# Local
agents-kit sync
agents-kit check --staged     # pre-commit: validate staged snapshot without dirtying worktree

# CI (pinned kit version)
agents-kit check --json
```

Gates: generated drift, skills frontmatter/triggers, rule references, memory presence/non-empty templates, MCP consistency/pins, nested governance read-only report.

## Scenario 5: Submodule Parent/Child (ms_rtc + MediaServo)

**Current implementation**: `ms_rtc` calls `3rdparty/MediaServo/scripts/agents/cli.py` through `./msrtc.sh agents sync` with `--source`/`--target-root`/`--targets`, generating host layers in the parent shell; `skills` symlinks into the submodule. AgentsKit now renders MCP plus OpenCode/CodeBuddy/Qoder adapters for P-mode (`--source` resolves adapter sources in the submodule, `--target-root` owns generated output; skills default copy, optional `delivery.skills=symlink`).

**AgentsKit support**:

```bash
agents-kit sync --source 3rdparty/MediaServo/.agents \
  --target-root . --targets .agents/targets.json
agents-kit check --source 3rdparty/MediaServo/.agents \
  --target-root . --targets .agents/targets.json
```

Constraints: submodule owns its source; parent owns its host declarations and generated layer; never copy rule bodies or write into submodule `.agents/`.

## Scenario 6: Worktrees and Nested Projects

- **Worktrees**: `agents-kit check --worktrees` / `sync --worktrees` checks/syncs generated layers across Git worktrees of the same repo, catching cases like missing `.mcp.json` in ms_rtc `deck`. Memory stays committed as today, no lock service.
- **Nested projects (MSRCS)**: `agents-kit check --nested` remains the lightweight read-only report; explicit multi-level collaboration uses `.agents/workspace.json` plus `agents-kit workspace validate/check/sync` (root owns aggregated generated layer, children stay read-only).

## Scenario 7: Offline / Intranet Hosts

- Use Gitee Release wheel/`.pyz` + `SHA256SUMS`, mirrored to an internal share or host cache `~/.cache/agents-kit/<version>/`.
- Repos without Gitee access can vendor the artifact or install wheels offline; pre-commit never auto-downloads, it prints clear install hints.

## Scenario 8: Developer Iterating Against Installed Projects

```bash
# Operate on any onboarded repo from source without replacing installed package
python3 -m agents_kit --repo /path/to/project check --json
python3 -m agents_kit --repo /path/to/project sync --dry-run --diff
python3 -m agents_kit mcp list --json --repo /path/to/project
python3 -m agents_kit --repo /path/to/project mcp status --json

# End-to-end shim / hook test
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --staged
```

`--repo PATH` selects the target project root (default cwd; must be an existing directory; accepted before/after subcommands). It is distinct from `--source/--target-root/--targets` (P-mode source/target/config overrides) and `AGENTS_KIT_DEV` (which kit implementation runs); `-h` documents this in English and zh-CN.

CI/production sets `AGENTS_KIT_FORBID_DEV=1`; dev mode never writes `kit.lock`.

## Scenario 9: Language Switching

```bash
agents-kit status --lang zh-CN
AGENTS_KIT_LANG=zh-CN agents-kit doctor
```

Default is English; docs have English primary files and `zh-CN` mirrors; generated/JSON keys stay stable identifiers.
