# ADR-0029: Single-Source Preset Authoring Under `.agents/`

- Status: Accepted (2026-12-21, owner-directed; amends ADR-0028)
- Related: [ADR-0003](0003-keep-dot-agents-source-of-truth.md), [ADR-0012](0012-packaging-resource-embedding.md), [ADR-0017](0017-built-in-preset-library.md), [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0024](0024-self-hosting-pack-bootstrap.md), [ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

After ADR-0028 made this repository self-host the full capability profile, `.agents/` and `packs/` both contained the same 187 built-in rule/skill/agent/team files (~930 KB each). That materialized-copy model was safe for consumers but made the authoring repository visibly duplicated and bloated. The owner requires a single source of truth under `.agents/` for everything except memory templates (project memory `.agents/memorys/` is state, while `packs/memorys/` are initialization seeds), while keeping the stable embedded `packs/...` asset contract for consumer projects.

## Decision

1. Make `.agents/` the single canonical authoring source in this repository for all governance content: built-in rule packs (17 packs, 105 files), 46 skills, 26 role cards and 10 teams, plus project-specific rules under `.agents/rules/agentskit/` and the local `.agents/agents/maintainer.md` role. Remove the duplicated content trees from `packs/`.
2. Keep `packs/` as a thin catalog/distribution layer with no duplicated content: `index.json`, `profiles/`, `targets/default.json`, `mcp/servers.json`, `memorys/` templates, `optional/`, category READMEs, `NOTICE.md` and `EVALUATION.md`. Project memory stays under `.agents/memorys/`; memory templates stay under `packs/memorys/` because they are seeds, not project state.
3. Preserve the stable logical pack contract for consumers. `agents_kit/resources.py` resolves logical `packs/{rules,skills,agents,teams}/...` paths to `.agents/...` in the authoring checkout (direct files such as `packs/index.json`, profiles, targets, MCP catalog and memory templates stay under `packs/`). `AGENTS_KIT_ASSETS` overrides and embedded package assets continue to use the complete logical `packs/` layout.
4. Assemble release assets at build time. `scripts/build_release.py` and `setup.py` use `resources.iter_asset_files()` to combine the thin `packs/` metadata/template layer, `templates/`, and the `.agents/` content referenced by `packs/index.json` into the embedded `_assets/packs/` tree. Local-only files (`agents/rules/agentskit/*`, `agents/agents/maintainer.md`) are never embedded in built-in packs. Packaging tests assert full logical-asset parity and exclusion of local-only files.
5. Keep self-hosting behavior consistent: the repository's `packs install --declared` / `kit.lock` ledger remains valid and idempotent (99 declared packs / 187 files, zero overrides, `packs_health` clean) but reads and writes the same canonical `.agents/` paths. Editing preset content happens once in `.agents/`; no symlinks or runtime redirection are introduced. `PACK_SOURCE_UPDATED` remains a consumer-project freshness warning when an upgraded kit's embedded pack source differs from an installed ledger baseline.
6. Keep project-specific rules and local roles separate from built-in pack entries (not listed in `packs/index.json`), so checkout resolution and release assembly can include only indexed built-in content.

## Consequences

- The authoring repo has one copy of preset content under `.agents/`; `packs/` drops from ~211 content/metadata files to a thin catalog/template layer (~24 files), eliminating the ~930 KB duplicate tree while preserving the exact consumer asset paths inside release artifacts.
- A single edit updates preset content for both self-hosting this repo and future release builds; `sync` and `check` continue to operate on `.agents/` as the only canonical tree.
- Checkout resource lookup has a documented logical-to-authoring mapping; installed artifacts remain self-contained with the complete logical `packs/` tree, so consumer behavior and `AGENTS_KIT_ASSETS` overrides are unchanged.
- Memory templates remain the deliberate exception (`packs/memorys/` templates vs `.agents/memorys/` project state); pack `upgrade`/3-way merge remains future work.
