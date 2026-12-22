# ADR-0030: Audit Remediation — Asset Integrity and Path Containment Hardening

- Status: Accepted (2026-12-21, owner-directed; delegated fixes from repo-audit)
- Related: [ADR-0012](0012-packaging-resource-embedding.md), [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0021](0021-post-review-hardening.md), [ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md), [ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

A full read-only repository audit after ADR-0029 found release/asset integrity and path-containment gaps: `iter_asset_files()` skipped auxiliary files in skill directories and tolerated corrupt indexes/missing sources; checkout logical lookups exposed local-only files; sdist builds did not include `.agents/` single-source content; asset walkers followed symlink files and included hidden files; release artifacts lost executable modes; lock paths, host source paths, write/link guards and rule links lacked containment validation; `packs install` ignored `forbidden_paths`; pack health hid unavailable pack sources; and the memory sidecar could remain permanently locked after a crashed rebuild. These are delegated security/reliability fixes; the MCP launcher fetch-policy gap remained an owner decision at the time of ADR-0030 and was subsequently resolved by ADR-0031.

## Decision

1. **Exact fail-closed asset assembly.** `resources.iter_asset_files()` walks every file in a skill directory (not only `SKILL.md`), skips hidden files/directories, and raises `ValueError` for corrupt indexes, invalid entries, missing indexed sources, duplicate logical assets, and symlinked assets. `build_release.py`/`setup.py` embed the complete logical `packs/` tree and preserve source permission bits; `MANIFEST.in` includes `.agents/{rules,skills,agents,teams}`, `packs/` and `templates/` so sdist→wheel builds remain complete.
2. **Checkout logical lookup parity.** Checkout resource resolution maps `packs/{rules,skills,agents,teams}/...` strictly through `packs/index.json` entries, so local-only files (`.agents/rules/agentskit/*`, `.agents/agents/maintainer.md`) are never exposed as pack resources. `list_files()` returns one consistent logical asset view in checkout and embedded artifacts.
3. **Containment guards.** Host source paths must be relative and remain inside the effective source root (absolute paths and `..` escapes fail with exit 2). The shared write/link guard rejects absolute/drive-relative/colon-prefixed paths and verifies `commonpath` containment. Kit lock paths must be safe repository-relative POSIX paths (`packs.files` under `.agents/`). Rules-gate Markdown link checks reject targets outside the repository before any filesystem existence check.
4. **Policy parity for pack installs.** `packs install` passes project `targets.forbidden_paths` to `apply_plan()` like `init`/`sync`/`mcp`/`adopt`, failing closed on forbidden pack destinations.
5. **Pack health distinguishes unavailable sources.** `status --json.lock.packs_health` adds `source_unavailable` (non-overridden files whose pack source cannot be resolved) and `check`/workspace drift emits warning `PACK_SOURCE_UNAVAILABLE`; `clean + stale + modified + missing + overridden + source_unavailable == total`.
6. **Sidecar stale-lock recovery.** `memory-cache.py` reclaims a stale `memory.sqlite.lock` (dead PID on POSIX or age > 300s) before failing `CACHE_BUSY`; the template asset stays byte-identical.
7. **Docs aligned with current behavior.** MANUAL onboarding reflects checkout/local-build distribution (public feed planned), dev-workflow commands label reserved flags/`upgrade` as planned and state actual lock ownership, `packs/README.md` points authors to `.agents/`, and EN/zh mirrors, backlog and memory are corrected.

## Consequences

- Release artifacts from checkout, pyz and sdist→wheel contain the same complete logical asset tree with correct modes; corrupt/missing sources fail the build instead of silently shipping partial packs.
- Local-only project files stay out of built-in packs in both checkout and release lookups; preview/check writes fail closed for path escapes and forbidden paths.
- Audit/status can no longer mask unavailable pack sources; sidecar hot cache recovers from crashed rebuilds.
- MCP launcher auto-fetch policy was resolved by owner adjudication D-01 option A in ADR-0031 (default fetch + explicit offline opt-out).
