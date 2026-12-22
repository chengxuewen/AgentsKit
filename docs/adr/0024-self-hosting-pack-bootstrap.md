# ADR-0024: Self-Hosting Pack Bootstrap with Recorded Local Overrides

- Status: Accepted (2026-12-21, owner-directed; amended by ADR-0028)
- Related: [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0021](0021-post-review-hardening.md), [ADR-0022](0022-adjudication-walkthrough-and-repo-audit-skills.md), [ADR-0028](0028-self-hosted-pack-freshness-and-declared-refresh.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

This repository declares preset packs in `.agents/targets.json.packs` but had no `.agents/kit.lock` pack ledger, only 4 of 22 `rules/common` files (3 customized AgentsKit rules), and a locally customized `self-governance` skill. Running `packs install rules/common` on the repository itself conflicted instead of bootstrapping, so the project could not dogfood its own pack installation flow; `check` also did not connect `targets.json.packs` declarations to the ledger.

## Decision

1. Add `packs install --adopt`: existing differing regular files are recorded as explicit local overrides instead of conflicts (or arbitrary overwrites), while missing pack files are installed and identical files are skipped. Lock records for overridden files carry `{sha256: <pack baseline>, pack, overridden: true}`. Symlink/directory and cross-pack conflicts remain non-forceable and fail closed with no writes; `--force` intentionally replaces an override with upstream pack content and clears the flag.
2. Extend `kit.lock` pack ledger handling to validate/preserve `overridden`; `drift`/workspace lock checks verify non-overridden pack file hashes and skip recorded overrides (local canonical sources remain editable). Add `PACK_DECLARATION_MISSING` warning when `targets.json.packs` declares an id absent from `kit.lock.packs.selected` while a pack ledger exists.
3. Bootstrap this repository with its own CLI: `packs install --adopt` its declared packs (`rules/common`, `skills/repo-audit`, `skills/self-governance`, `skills/doc-audit`, `skills/adjudication-walkthrough`), committing `.agents/kit.lock`, the missing 19 generic `rules/common` files, and keeping 3 customized rules + the local `self-governance` skill as explicit overrides (`commit-message.md` remains a project-local extra).
4. Add regression tests for adopt/override/force semantics and a repository self-hosting test asserting lock/declarations/hash consistency; document self-bootstrap in README/MANUAL/PROTOCOL/memory.

## Consequences

- AgentsKit now dogfoods `packs install` including rules/common and skills; local project-specific overrides are explicit, auditable and protected from accidental overwrite.
- Consumers can also adopt existing customized projects incrementally; default `packs install` remains conflict-safe without `--adopt`, and future `upgrade`/3-way merge can build on recorded baseline hashes + overrides.
- No runtime dependency or CLI schema break; `--force` remains the explicit reset-to-upstream path until 3-way merge lands.
