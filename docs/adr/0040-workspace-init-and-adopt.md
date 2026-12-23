# ADR-0040: Workspace Init and Discovery Adopt

- Status: Accepted (2026-12-23, backlog follow-up to ADR-0020)
- Related: [ADR-0020](0020-multi-workspace-manifest.md), [PROTOCOL.md](../../PROTOCOL.md), [docs/12-cli-reference.md](../12-cli-reference.md)

## Context

ADR-0020 introduced the explicit `.agents/workspace.json` schema and `workspace list/validate/check/sync`, but creating or adopting manifests for existing nested/submodule layouts still required hand-writing member ids, paths, parents and inheritance lists. The backlog tracked `workspace init/adopt` as the missing bootstrap path. Discovery must stay deterministic, workspace-contained and fail-closed: it must not follow symlink member sources, overwrite an existing manifest, write into child member trees or auto-detect workspace mode in single-project commands.

## Decision

1. **`workspace init` creates a root-only manifest.** `agents-kit workspace init [--id ROOT_ID] [--dry-run] [--json] [--repo PATH]` writes schema 1 `.agents/workspace.json` with one root member (`path: "."`, `parent: null`, `inherit: []`). It requires an existing real root `.agents/` directory (not a symlink); creating top-level targets/MCP configs remains `agents-kit init`. It refuses to overwrite an existing manifest. Root id defaults to the validated repo basename or `root`, or an explicit `--id` matching `[A-Za-z0-9][A-Za-z0-9_.-]*`.
2. **`workspace adopt` discovers nested `.agents/` members.** `agents-kit workspace adopt [--check|--write] [--id ROOT_ID] [--inherit SURFACES|all|none] [--json] [--repo PATH]` is read-only by default (`--check`); `--write` writes only when no manifest exists. Discovery walks non-hidden/non-build directories (skips symlinked directories and build/cache/pack/template directories), treats directories containing a real `.agents/` directory as members, records symlinked `.agents/` paths in `skipped`, assigns each member the nearest discovered ancestor path as parent (or root), derives unique deterministic ids from leaf basenames with `-2`, `-3` suffixes on collision, and rejects case-insensitive duplicate member paths or member depth > 16 before writing.
3. **Inheritance default and override.** For adopted non-root members, `--inherit` defaults to `all` (`mcp,rules,skills,agents,teams`) so nested members initially share ancestor governance views; `--inherit none` writes `[]`; a comma list enables only those canonical surfaces. Root members always keep `inherit: []`.
4. **Existing manifests are never overwritten.** If `.agents/workspace.json` already exists, `workspace adopt` validates it and reports `manifest_present: true`, `migratable: false`, `valid` and findings with no writes; exit is `0` when valid, `1` when validation has errors, and `2` when the manifest is malformed or the command arguments are invalid. `--write` remains a no-op on an existing manifest.
5. **Outputs, guards and exit codes.** `workspace init` JSON returns `repo`, `manifest`, `root_id`, `members`, `dry_run`, `written`; `workspace adopt` JSON returns `repo`, `manifest`, `manifest_present`, `migratable`, `valid`, `root_id`, `members`, `findings`, `skipped`, `would_write`, `written`. Writes go through the guarded transactional `RenderPlan` (honoring root `forbidden_paths`) and only touch `.agents/workspace.json`; no member `.agents/`, host layer, `kit.lock` or generated layer is modified. `workspace init`/`adopt` exit `0` on success/report, `1` for invalid existing-manifest validation, and `2` for usage/config/guard errors. Subsequent `workspace validate/check/sync` remains explicit; single-project `sync`/`check` never auto-detect workspace mode.

## Consequences

- Existing parent/child/grandchild layouts can be bootstrapped deterministically without hand-writing JSON, while generated manifests remain ordinary explicit schema 1 manifests editable by users.
- Discovery fails closed on symlinked `.agents/`, duplicate paths and over-depth layouts; existing manifests are never overwritten.
- `workspace init` gives a minimal root-only starting point for manually curated manifests; `workspace adopt --check` previews discovery safely.
- Boundaries unchanged: no shared-memory promotion, no workspace-level upgrade/lock bookkeeping, no manifest merge beyond initial discovery, and no hidden second configuration tree.
