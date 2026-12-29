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
- After `init`: `.agents/targets.json` schema 3, `.agents/mcp.json` schema 2 with explicit four built-ins (`local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`; codegraph/serena enabled by default), `.agents/mcp.local.json.example`, declared initial rule packs under `.agents/rules/`, and `scripts/agents/mcp-launch.py` plus `mcp-launch.sh` / `mcp-launch.cmd` wrappers. `init` does not write root docs, generated host configs or `kit.lock`; `packs install` writes the pack ledger and records/refreshes `lock.files` baselines for matching known kit template outputs (customized/unrelated files stay unmanaged).
- After `sync`: `.mcp.json` and `.opencode/opencode.json` generated MCP config, enabled host adapter outputs, and generated marker regions in existing root docs. Active memory or eligible MCP creates a minimal `AGENTS.md` with all three marker pairs; existing markerless docs gain only the missing `agents-mcp` pair when MCP is active. `init` itself writes root docs only with `--with-root-docs`; other root project docs (`SKILL.md`, `CONSTRAINTS.md`) remain project-owned; hooks/CI remain explicit project integration.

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

1. Developers update built-in skills/rules/roles/teams once under `.agents/` in AgentsKit (single authoring source, ADR-0029), test and release `vX.Y.Z`; release builds assemble the logical embedded `packs/` tree.
2. New projects select presets with `agents-kit packs install minimal` (or specific pack ids / `--only`); existing projects refresh declared packs with `agents-kit packs install --declared` (preserving recorded overrides) and run:

```bash
agents-kit packs install --declared
agents-kit sync
agents-kit check
```

- `upgrade` provides a read-only hash-based 3-way plan (`--dry-run`), strict fail-closed apply of clean plans (conflicts/unavailable packs block with zero writes) and opt-in `--write-rejects` `.rej` candidates (ADR-0039) for packs and mapped `lock.files` template targets; unknown `lock.files` paths fail closed. `packs install --declared` remains the direct current-kit refresh path.
- Interrupted multi-file writes leave a durable journal under `.cache/agents-kit/transaction/`; `check` reports `TRANSACTION_JOURNAL_PENDING` and `agents-kit recover` (plan by default, `--write` restores) handles crash recovery (ADR-0043).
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
agents-kit check              # validate the working tree
agents-kit check --staged     # pre-commit: validate the staged Git index snapshot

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

- **Worktrees**: `agents-kit check --worktrees` validates generated layers across all registered Git worktrees of the repo (JSON returns per-worktree results and flattened findings), catching cases like missing `.mcp.json` in ms_rtc `deck`; `sync --worktrees` runs sync sequentially in each worktree (preview with `--dry-run --diff`). Memory stays committed as today, no lock service.
- **Nested projects (MSRCS)**: `agents-kit check --nested` remains the lightweight read-only report; explicit multi-level collaboration uses `.agents/workspace.json` plus `agents-kit workspace init` / `workspace adopt --check/--write` / `lock --write` / `upgrade` / `promote-memory --from --to --files --write` / `validate/check/sync` (adopt discovers nested real `.agents/` members without overwriting existing manifests; lock snapshots member lock state in root `.agents/workspace.lock`; upgrade atomically upgrades initialized members and refreshes the ledger with fail-closed blocked members and `.rej` candidates; promote-memory is the only explicit memory copy/merge path with plan-by-default/conflict fail-closed; root owns aggregated generated layer, children stay read-only for default sync).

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
AGENTS_KIT_DEV=/path/to/AgentsKit tools/agents-kit check --json
```

`--repo PATH` selects the target project root (default cwd; must be an existing directory; accepted before/after subcommands). It is distinct from `--source/--target-root/--targets` (P-mode source/target/config overrides) and `AGENTS_KIT_DEV` (which kit implementation runs); `-h` documents this in English and zh-CN.

CI/production sets `AGENTS_KIT_FORBID_DEV=1`; dev mode never writes `kit.lock`.

## Scenario 9: Language Switching

```bash
agents-kit status --lang zh-CN
AGENTS_KIT_LANG=zh-CN agents-kit doctor
```

Default is English; docs have English primary files and `zh-CN` mirrors; generated/JSON keys stay stable identifiers.
