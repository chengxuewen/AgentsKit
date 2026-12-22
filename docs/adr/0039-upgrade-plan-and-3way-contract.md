# ADR-0039: Explicit Upgrade Planning and Hash-Based 3-Way Contract

- Status: Accepted (2026-12-22, owner approved ADR + dry-run planning slice)
- Related: [docs/05-distribution.md](../05-distribution.md), [docs/12-cli-reference.md](../12-cli-reference.md), [docs/13-configuration-reference.md](../13-configuration-reference.md), [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0024](0024-self-hosting-pack-bootstrap.md), [ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md), [ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md)

## Context

`agents-kit upgrade` has been an accepted CLI placeholder that exits 2. The kit already records `.agents/kit.lock` (`kit_version`, artifact metadata, `files`, and `packs.files` with baseline SHA-256 hashes and override flags), and `packs install --declared` can refresh declared packs from the running kit while preserving overrides and failing closed on conflicts. What is missing is a versioned upgrade contract: how the target version is selected, which files are candidates, how local modifications are classified, what dry-run reports, and what guarantees an apply operation must uphold. AgentsKit is stdlib-only and offline by default, so upgrade must not implicitly fetch artifacts or partially write a project.

## Decision

1. **Modes and version assertion.** Provide `agents-kit upgrade [--to VERSION] [--dry-run] [--json] [--repo PATH]`. `--to` defaults to the running kit's base version and must equal that running version, because target content comes from the running artifact's embedded assets. No network fetch, download or implicit version switch is performed; to upgrade to version X, run the released X artifact (for example from cache/CI) and plan/apply with it. `--dry-run` is read-only and may run in dev mode (`dev_mode: true`); actual apply requires a released non-dev artifact and dev mode must never write `kit.lock`.
2. **Preconditions and fail-closed behavior.** Planning requires initialized `.agents/targets.json` and `.agents/kit.lock`; missing/invalid config or lock, missing lock, invalid/mismatched target version and malformed arguments exit 2. Planning never writes files, lock, or cache. Symlinks/directories/escaping/unreadable targets, unavailable selected packs, destination collisions, pack ownership changes and unsupported generic `lock.files` entries become conflicts or blockers.
3. **Hash-based 3-way plan.** For every destination in the union of `lock.packs.files` and files resolved from the running kit for selected packs, compare old baseline hash, current local hash and target hash using the stable action vocabulary:
   - `unchanged`: local already matches target, or upstream equals baseline while local was modified (keep the local modification), or file is already absent after upstream removal.
   - `create`: not present in the lock baseline, missing locally, and present in the target package.
   - `update`: local matches baseline and target differs.
   - `delete`: baseline file is gone from target content and local still matches baseline.
   - `preserve_override`: recorded `overridden: true` file exists and is preserved; `upstream_changed` reports baseline-vs-target difference (local is never overwritten).
   - `conflict`: local differs from both baseline and target, local is missing despite a baseline, an untracked file differs from target, local modification conflicts with upstream removal, a recorded override is missing locally, target is symlink/directory/escaped/unreadable, source pack is unavailable, ownership/collision conflicts, or generic `lock.files` entries exist (template upgrade mapping is deferred).
   Each plan action carries `path`, `action`, optional `pack`, `reason`, old/local/new SHA-256 where available, `overridden` and `upstream_changed` where applicable.
4. **Plan output and exit codes.** JSON is deterministic/sorted with `schema`, `dry_run`, `repo`, `targets_path`, `lock_path`, `tool_version`, `current_version` (lock), `targets_version`, `target_version`, `version_updates: {lock, targets}`, `dev_mode`, `actions[]`, `counts` (`unchanged/create/update/delete/preserve_override/conflict`), `conflicts[]`, `unavailable_packs[]`, `ok`, and `sync_after_apply`. Dry-run exits `0` when clean, `1` when conflicts or unavailable packs exist, and `2` for usage/config/version errors. `sync_after_apply` is true when version metadata or file actions (`create`/`update`/`delete`) change; generated layer refresh remains a separate explicit `sync` after apply.
5. **Version metadata.** The plan reports lock `kit_version`, targets `kit_version`, running tool version and target version. Apply will update `lock.kit_version` and `targets.json.kit_version` only when they differ from target, preserving all other fields; `adopt`/`init`/`sync` ownership rules are unchanged. Version updates happen only in explicit non-dev upgrade apply.
6. **Queued apply contract (next slice).** Apply must refuse dev mode and any conflicts/unavailable packs before writing anything, then apply only guarded/atomic `create`/`update`/`delete` operations, preserve overrides, update pack ledger baselines and version metadata, and never auto-`sync`. Conflicts keep local files untouched and write target upstream content to `<path>.rej` (or an explicit structured report) for manual review; modified local files are never deleted. Generic `lock.files` template 3-way merge and lock writing remain deferred until template source mapping exists; dry-run already fails closed on non-empty `lock.files`.
7. **Relationship to packs install.** `packs install --declared` remains the immediate current-kit pack refresh command. `upgrade` is the explicit versioned plan/apply path and shares the same hash-baseline classification. Remote/shared packs, independent pack version metadata and automatic artifact download remain out of scope.

## Consequences

- Users get a deterministic, offline, read-only preview of version, file and conflict changes before any write; scripts can consume `--json` safely.
- The `--to` assertion prevents mislabeled upgrades from mismatched artifacts; target release selection stays explicit through artifact/cache/CI orchestration.
- Local modifications and recorded overrides are never silently overwritten; unknown/unsupported inputs fail closed.
- Conservative conflicts are visible early; dry-run does not require a merge engine because the lock baseline is hash-based (unresolved local/upstream divergence is reported as a conflict, not auto-merged).
- Some pack classification logic overlaps with `packs install`; future apply work should share helpers to avoid drift. Apply, `.rej` writing, generic template lock files and public release upload remain tracked follow-up work.

## Implementation status (2026-12-22)

Implemented: read-only `upgrade --to VERSION --dry-run [--json]` planning with the action/conflict/version shape above, localized human output, help examples and tests; `upgrade` without `--dry-run` exits 2 with a localized "apply is not implemented yet" error. Pending: guarded apply/atomic writes, `.rej` candidate files, generic `lock.files` template upgrade mapping and public release upload automation.
