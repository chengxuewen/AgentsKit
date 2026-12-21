# ADR-0025: Repo-Audit Hardening (Safe Prune, Binary Packs, Initial Rule Materialization, Status Summary)

- Status: Accepted (2026-12-21, owner-directed follow-up to `/repo-audit full`)
- Related: [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0021](0021-post-review-hardening.md), [ADR-0024](0024-self-hosting-pack-bootstrap.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

The full repository audit found destructive/behavioral edges: `sync --prune` could classify unmarked user-managed host skill directories and foreign symlinks as stale; `packs install` remained text-only while adapters/workspace preserved binary assets and executable modes; `init --languages` declared `rules/<lang>` packs without materializing files (and `check` was clean without a ledger); `status --json` omitted pack-ledger statistics; and `packs install --adopt --dry-run` printed completed-tense override messages.

## Decision

1. **Conservative stale pruning.** Remove the legacy "any unmarked host skill directory with SKILL.md is stale" heuristic; only marker-owned copied directories, header-marked files, and `.agents`-targeted kit-managed symlinks are stale. Unmarked host-only skills/symlinks are preserved by `sync --prune`.
2. **Binary/executable pack materialization.** `packs install` reads pack resources as bytes and preserves filesystem mode (`resources.file_mode`) through `PlannedFile(mode=...)`; readable UTF-8 bytes still produce unified text diffs. Pack destinations and ledger hashes remain byte-based.
3. **Init materializes declared rule packs.** `init` now materializes all declared initial installable packs from `targets.packs` (default `rules/common` plus `--languages rules/<lang>`), preserving bytes/mode and rejecting unknown language packs before any write. `rules/common` is present so language rule links (`../common/*.md`) resolve and `init -> sync -> check` is clean without a note about missing rule files.
4. **Status pack summary.** `status --json` lock summary adds `packs_selected`, `packs_file_count`, `packs_overridden`.
5. **Dry-run wording.** `packs install --adopt --dry-run` reports `would keep local override (not recorded)` instead of completed-tense output.

## Consequences

- `sync --prune` no longer removes user-owned unmarked host skills or foreign symlinks; kit-owned stale entries still require explicit `--prune`.
- `init` writes `.agents/rules/common/**` and selected language rule packs (still no `kit.lock`, skills/memory templates or generated MCP layer; `packs install`/`sync` remain separate); docs updated.
- Future/optional binary or script packs materialize byte-safely with executable bits when backed by filesystem resources (zip-embedded assets default to 0o644).
- No CLI schema break; existing tests adjusted for init materialization and new regression tests cover all five fixes.
