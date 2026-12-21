# ADR-0019: Pack Install and Multi-Host Adapter Rendering

- Status: Accepted (2026-12-21, user-adjudicated step by step)
- Related: [ADR-0016](0016-self-governance-non-mcp-transition.md), [ADR-0017](0017-built-in-preset-library.md), [ADR-0018](0018-preset-expansion-phase-two.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

Consumer projects previously received skills/rules/roles/teams/memory templates only by manually copying files from `packs/` into `.agents/`, while `sync` rendered only the MCP layer and the CodeBuddy/Qoder/OpenCode agent adapters were skeletons. Existing workspace CLIs (notably `ms_rtc`'s `agents sync`) install skills and adapt role cards to multiple agent hosts, so AgentsKit needs a first-class CLI path for both source materialization and host rendering without weakening the single-source and guard invariants.

## Decision

1. **Separate source installation from generated-layer sync.** Add `agents-kit packs install <profile|pack-id...>` to materialize selected presets from embedded `packs/index.json` entries (or a named profile) into `<repo>/.agents/`, supporting `--only rules,skills,agents,teams,memorys`, `--dry-run`, `--diff`, and `--force`. `sync` remains generated-layer only and never writes `.agents/`.
2. **Conflict-safe ownership and bookkeeping.** Identical files are idempotent; files whose hash matches the previous lock entry are safely updated; differing/unknown files are preserved and reported as conflicts (exit 1, fail-closed with no writes) unless `--force`. Installed pack ids are deduplicated/appended to `.agents/targets.json` `packs`, and `.agents/kit.lock` gains an optional `packs` ledger (`selected[]` plus per-path `{sha256, pack}`). Dev mode still never modifies `kit.lock`; it installs files/targets with a warning.
3. **Profiles must be closed.** Preset profiles include transitive skill references from their roles/teams and role references from their teams, so installing any built-in profile yields a project that passes the skills gate without manual additions.
4. **Implement OpenCode, CodeBuddy and Qoder adapters.** `sync` renders all declared surfaces of enabled hosts by default and `check` validates adapter drift:
   - OpenCode: native `.agents/skills`, rendered agents under `.opencode/agents`, OpenCode `instructions[]` preserved as host-owned, optional rules if declared.
   - CodeBuddy: rules converted to `.codebuddy/rules/**/*.mdc` with `description`/`globs`/`alwaysApply`, skills copied to `.codebuddy/skills`, agents rendered under `.codebuddy/agents`.
   - Qoder: rules copied to `.qoder/rules`, skills copied to `.qoder/skills`, agents rendered under `.qoder/agents`.
   Host paths are configurable in `targets.json`; `claude`/`cursor`/`codex` remain disabled.
5. **Configurable delivery modes.** Each host accepts `delivery` (`native|copy|symlink`) with defaults `native` for OpenCode skills and `copy` for other generated assets. Symlink delivery is explicit opt-in with dedicated guard support, and is rejected for agents (permission downgrade needs rendered files) and CodeBuddy rules (`.mdc` conversion needs generated content).
6. **Unified safe role permission downgrade.** For `read_only: true`, adapters strip write/exec tools from `tools` and add host-specific `permission` deny fields (`opencode`: edit/write/bash; `codebuddy`/`qoder`: edit/write/shell/bash), preserving role body/output/stop contracts. Generated cards/rules carry the stable header after frontmatter (or at top for plain rules), never the kit version.
7. **P-mode compatibility.** Adapter sources resolve relative to `--source` while generated outputs resolve relative to `--target-root`, so submodule sources remain untouched while parent host layers are rendered and drift-checked.

## Consequences

- Consumer projects can bootstrap `.agents/` from curated profiles or individual packs and render OpenCode/CodeBuddy/Qoder assets in one `packs install -> sync -> check` flow.
- Existing `sync`/`check` contracts remain deterministic and idempotent; `check` now reports `ADAPTER_*` findings in the `drift` gate and `check`/`sync` JSON expose adapter warnings for unsupported surfaces/unknown hosts.
- Preset profile sizes increased to be reference-closed (minimal 43, frontend 49, backend-security 68); `standard`/`full` remain unchanged.
- Symlink delivery is POSIX-oriented; Windows can still use the default copy mode.
- Remaining roadmap: `upgrade`/3-way merge for installed pack files and public release upload; multi-workspace hierarchy landed in ADR-0020 and root AGENTS marker rendering/host contract updates landed in ADR-0021.
