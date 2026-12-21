# ADR-0020: Explicit Multi-Workspace Manifest and Aggregated Root Rendering

- Status: Accepted (2026-12-21, user-adjudicated step by step)
- Related: [ADR-0016](0016-self-governance-non-mcp-transition.md), [ADR-0019](0019-packs-install-and-multihost-adapters.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

Submodule parent/child layouts (e.g. `ms_rtc` + `3rdparty/MediaServo`) previously required single-hop P-mode flags, while nested members (`MediaServo/deck`) had only a read-only `check --nested` report. Projects need explicit multi-level collaboration for rules, skills, agents, teams, MCP and memory without copying governance into each repository, without writing into submodule sources/generated layers, and without guessing relationships from directory scans.

## Decision

1. **Explicit central manifest.** A workspace root declares `<root>/.agents/workspace.json` (schema 1). `members[]` includes the root entry (`path: "."`, `parent: null`, `inherit: []`) and every child/grandchild with `id`, workspace-relative `path`, `parent` id, and explicit `inherit` surface list (`mcp`, `rules`, `skills`, `agents`, `teams`). Default is no inheritance; inheritance propagates edge-by-edge through the parent's resolved view. Invalid ids/paths, duplicates, missing members/.agents, missing parents, multiple/missing roots, cycles, path escapes and depth > 16 fail validation.
2. **Member minimum and read-only children.** Every member must have `.agents/`; `.agents/targets.json` and `.agents/mcp.json` are optional (source-only nodes). The root own all host declarations and generated layers; child `.agents/` and child host layers are never written by workspace commands.
3. **Precedence.** For node-local resolved views and member queries: catalog < ancestor chain (root → …) < node own `.agents/` < host override layer. Same-name items are reported as shadow warnings; node-local wins. For the workspace root generated layer, aggregate all members' governance sources with deeper/more-specific members overriding shallower ones; equal-depth members with differing content for the same relative path are an error (`WORKSPACE_CONFLICT`). MCP remains host-owned: non-root member MCP configs are merged in depth order and root `.agents/mcp.json` is applied last as the highest host override.
4. **Memory boundary.** Each node's `.agents/memorys/` is writable only by that node. Ancestors are exposed as read-only excerpts/references in `workspace list`/`workspace check --json`; no copying or auto-merging, and explicit promotion is future work.
5. **CLI surface.** Add `agents-kit workspace list|validate|check|sync` with `--repo`, `--json` (list/validate/check/sync), `--node` (list/check; sync only accepts root id) and sync `--dry-run`/`--diff`. Existing single-project `sync`/`check` remain unchanged and do not auto-detect the manifest.
6. **Fail-closed behavior.** `workspace validate`/`workspace check` report errors with exit 1; `workspace sync` refuses any manifest/path/cycle/depth/conflict error and writes nothing (exit 2). `workspace check` additionally runs per-member `skills`/`rules`/`memory` gates and validates root generated-layer adapter/MCP drift. Symlink delivery is rejected for aggregated workspace sources.
7. **Workspace finding codes.** `WORKSPACE_MEMBER_INVALID`, `WORKSPACE_DUPLICATE_ID`, `WORKSPACE_DUPLICATE_PATH`, `WORKSPACE_ROOT_MISSING`, `WORKSPACE_ROOT_MULTIPLE`, `WORKSPACE_ROOT_PATH`, `WORKSPACE_ROOT_INHERIT`, `WORKSPACE_PARENT_MISSING`, `WORKSPACE_CYCLE`, `WORKSPACE_DEPTH_EXCEEDED`, `WORKSPACE_PATH_ESCAPE`, `WORKSPACE_MEMBER_MISSING`, `WORKSPACE_AGENTS_MISSING`, `WORKSPACE_FILE_UNREADABLE`, `WORKSPACE_CONFLICT`, `WORKSPACE_SHADOWED` (warning), `WORKSPACE_MCP_INVALID`, `WORKSPACE_TARGETS_INVALID`, `WORKSPACE_ROOT_TARGETS_MISSING`, plus existing gate/MCP/`ADAPTER_*` codes.

## Consequences

- Multi-level submodule workspaces are validated deterministically, and the root shell receives one aggregated OpenCode/CodeBuddy/Qoder/MCP generated layer without touching child sources.
- `workspace list --json` shows each node's resolved surface origins and read-only ancestor memory excerpts; `workspace check --node` supports member diagnostics while full check validates the root generated layer.
- No second config tree is introduced: the manifest lives in `.agents/`; `.agents/` remains the single source of truth.
- Future work: explicit shared-memory promotion, workspace-level upgrade/lock bookkeeping, and richer per-node host ownership if needed.
