# ADR-0041: Explicit Workspace Memory Promotion

- Status: Accepted (2026-12-23, workspace memory backlog follow-up to ADR-0020)
- Related: [ADR-0020](0020-multi-workspace-manifest.md), [ADR-0026](0026-memory-architecture.md), [ADR-0040](0040-workspace-init-and-adopt.md), [PROTOCOL.md](../../PROTOCOL.md), [docs/12-cli-reference.md](../12-cli-reference.md), [docs/10-memory-architecture.md](../10-memory-architecture.md)

## Context

ADR-0020 keeps each workspace member's `.agents/memorys/` locally writable and exposes ancestor memory only as read-only excerpts in `workspace list`/`workspace check --json`; automatic cross-node copying/merging is intentionally forbidden. Sharing memory between root/ancestor and child/sibling members therefore had no explicit path: users had to copy content manually and could easily overwrite local notes or duplicate sections. The workspace backlog tracked explicit shared-memory promotion while preserving read-only default summaries and fail-closed workspace boundaries.

## Decision

1. **Dedicated explicit command.** Add `agents-kit workspace promote-memory --from MEMBER --to MEMBER --files LIST [--mode merge|copy] [--force] [--write] [--diff] [--json] [--repo PATH]`. It is the only workspace command allowed to write memory files of a target member other than the root; `workspace list/validate/check/sync` remain read-only for ancestor memory and never auto-copy/merge. Source and target must be distinct valid members of a valid workspace manifest (ancestor→descendant sharing, descendant→ancestor promotion and sibling copy/merge are all explicit caller choices).
2. **Safe file selection and input checks.** `--files` is required and accepts comma-separated simple `.md` basenames (with or without `.md`), validated against `^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$`; path separators/`..`/hidden names are rejected. Each source `.agents/memorys/<name>` must be a real regular non-symlinked non-empty UTF-8 file. Workspace validation must be error-free before promotion. Source members are read-only; only the target member's `.agents/memorys/<name>` paths are planned for writes.
3. **Merge and copy modes.** `--mode merge` (default) creates a missing target from source, leaves an existing target unchanged when it already contains the exact source text (idempotent), and otherwise appends source text with deterministic blank-line separation. `--mode copy` creates/keeps identical targets, replaces differing targets only with explicit `--force`, and otherwise reports a conflict. Any conflict (including non-regular/unreadable UTF-8 target memory path or copy overwrite without `--force`) blocks the entire operation with zero writes and exit `1`.
4. **Plan by default, guarded transactional write.** Without `--write` the command returns a read-only plan (`would_write`, `diff` with `--diff`, no filesystem changes). With `--write` and no conflicts it applies through the guarded transactional `RenderPlan` (backup/rollback on failure), honoring target-member `forbidden_paths` for member-relative `.agents/memorys/<name>` and root `forbidden_paths` for workspace-relative paths. It writes only target memory files and never touches source/target configs, host layers, manifests, `.agents/kit.lock` or generated layers.
5. **JSON and exit codes.** JSON contains `repo`, `from`, `to`, `mode`, `force`, `write`, `ok`, `applied`, `files[]` (`name`, `source_path`, `target_path`, `action`, optional `reason`; actions `create`/`update`/`unchanged`/`conflict`), `counts`, `conflicts[]`, `diff`, `would_write[]`, `written[]`. Exit `0` on a clean plan/applied write (including no-op), `1` on conflicts (zero writes), `2` on manifest/validation/arguments/source/guard errors. Human output is localized (en/zh-CN) and prints per-file actions, conflicts, wrote/would-write lines and check-next hint.
6. **Boundaries.** Promotion never deletes/renames memory files, never edits ancestor read-only summaries implicitly, never replaces `memory_propose` staging (which still requires explicit review), and does not add locks, daemons or background sync. Existing workspaces remain unchanged until an explicit command with `--write`.

## Consequences

- Users gain an explicit, deterministic and idempotent way to propagate shared root/ancestor memory into children or promote child memory upward/sideways without sacrificing local ownership or default read-only summaries.
- Copy overwrites require `--force`; conflicts fail closed; writes are transactional and guarded; source members stay untouched.
- Default `workspace list/check/sync` behavior and single-project memory boundaries are preserved.
- Remaining backlog: upstream AGENTS worker coordination (workspace-level upgrade/lock bookkeeping implemented by ADR-0042; durable crash recovery by ADR-0043).
