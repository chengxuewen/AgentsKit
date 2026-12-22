# ADR-0028: Self-Hosted Pack Freshness and Declared Refresh

- Status: Accepted (2026-12-21, owner-directed; amended by ADR-0029)
- Related: [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0024](0024-self-hosting-pack-bootstrap.md), [ADR-0025](0025-repo-audit-hardening.md), [ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

This repository self-hosts its `.agents/` governance tree by materializing selected built-in packs (`rules/common` and skills) from `packs/` and recording them in `.agents/kit.lock`. Materialized copies are intentional: `.agents/` remains the single canonical tree read by agents, adapters, `sync` and `check`, while `packs/` is the preset library embedded for consumers. However, the pack ledger only compared installed files with their recorded lock snapshot, not with the current pack sources. Editing a pack under `packs/` left the self-hosted `.agents/` copies stale while `check` passed, and refreshing required repeating the full selector list manually.

## Decision

1. Keep materialized copies in `.agents/` instead of symlinking or aliasing to `packs/`, which would weaken the canonical source contract, filesystem guards and cross-platform distribution. Treat `.agents/` as the consumed project instance and `packs/` as the upstream preset source, linked by the pack ledger.
2. Extend the drift gate (`check` and workspace root checks) with `PACK_SOURCE_UPDATED` warnings: when current bundled/checkout pack content differs from the ledger baseline for a managed file whose on-disk content still equals that baseline, or from the baseline of a recorded local override, report the path and pack id. Managed local edits remain errors (`DRIFT_PACK_MISMATCH`). The gate stays read-only and cache-independent. Warnings do not fail `check`, so a consumer with an older installed pack snapshot remains valid until it refreshes.
3. Add `agents-kit packs install --declared`: select the pack ids declared in `.agents/targets.json.packs` instead of positional selectors (mutually exclusive with selectors; exit 2 when none are declared). Without `--force`, it safely updates unmodified managed files, preserves recorded overrides and refreshes their baseline hashes, and prunes stale same-pack records. Combine with `--adopt` when bootstrapping a customized repo and with `--dry-run`/`--diff` for review.
4. Update self-host workflow and docs: bootstrap with `packs install --declared --adopt`, refresh after editing `packs/` with `packs install --declared`; keep `packs install <selectors>` behavior unchanged.
5. Minimize whole-file overrides and self-host the full pack capability set. Project-specific rules for this repository live in a project-owned local rule pack `.agents/rules/agentskit/*.md` (not listed in `packs/index.json`), while all pack-installed directories keep pristine upstream copies. This repository installs the full capability profile via its own CLI (`packs install full --only rules,skills,agents,teams`), materializing all 17 rule packs (105 rule files), 46 skills, 26 role cards and 10 expert teams under `.agents/` (99 declared pack ids, 187 ledger files, zero overrides); `sync` renders all roles to `.opencode/agents/` and the generated `AGENTS.md` skills index lists all 46 skills so AI in this project can use every built-in capability. `memorys/*` pack entries remain templates for project initialization rather than installed over the repository's real canonical memory.
6. Extend `status --json.lock.packs_health` with read-only pack health: `total`, `clean` count and path lists for `stale` (unmodified managed files older than current pack source), `modified` (local edits not recorded as overrides), `missing`, `overridden`, and `override_source_updated` (override baseline older than upstream). Existing `packs_selected`/`packs_file_count`/`packs_overridden` remain stable.
7. When `packs install` runs with `--dry-run --diff`, overridden files whose upstream pack content changed since the recorded baseline also print an informational unified diff from local override to current upstream content. It never merges or overwrites automatically.
8. Keep consumer checks warning-only for stale pack sources, while this repository's self-hosting test asserts `packs_health` has no stale/modified/missing/override-updated entries and `check --json` has zero findings, giving self-host CI a strict guard without breaking consumer upgrades.

## Consequences

- Accidental drift between `packs/` and self-hosted `.agents/` is visible in `check`; the repository self-host test fails on freshness warnings or dirty health.
- Self-hosting uses a declaration-driven refresh and pristine pack copies with local rules in `.agents/rules/agentskit/`; no new subcommand tree, dependency, or `sync` writes into `.agents/`.
- Overrides are explicit last-resort customizations; upstream changes to an overridden file are visible through `--dry-run --diff` and `packs_health.override_source_updated`.
- Pack `upgrade`/3-way merge remains future work; overrides keep local content and only refresh their upstream baseline.
