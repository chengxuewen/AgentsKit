# 07 · Migration Plan for Existing Repositories

English | [简体中文](zh-CN/07-migration.md)

## Target Repositories and Current State

| Repo | Existing generator/entry | Targets location & schema | Migration notes |
|---|---|---|---|
| OpenDIADS | `scripts/agents/{agents-cli,hubs-links,mcp-links,skills-links}.py` | `.agents/agents/targets.json`, `targets[]` | Start read-only; existing `check --staged` reference |
| PolyOrch | `.agents/agents/targets.json`, own `scripts/agents/` | `targets[]` | Keep `.opencode/lsp-*` wrappers; LSP not kit-managed |
| ms_rtc + MediaServo | `3rdparty/MediaServo/scripts/agents/cli.py` + `msrtc.sh agents` | `.agents/targets.json`, `hosts[]` | P-mode parent/child; keep pre-commit; worktree generated-layer consistency |
| MSRCS | `repo.sh agents` + `scripts/agent-*.py` | `scripts/agent-targets.json`, `targets[]` | CodeBuddy render, governance ledger, nested subprojects; nested read-only report |
| OmniLet | `scripts/agent-*.py` + `scripts/mcp-serve.mjs` | `scripts/agent-targets.json`, `hosts[]` | No root `.mcp.json`; MCP launcher differs; decide whether to generate `.mcp.json` |
| ModuKit | `scripts/agents/agent-*.py` | `scripts/agents/agent-targets.json`, `targets[]` | 52 skills/84 rules/7 roles; preserve codebuddy/qoder render and read-only role denies |

## Migration Principles

1. **Read-only first, write later**: `adopt --check` and `check` compare existing output read-only; only after equivalence, `adopt --write`.
2. **Keep project entrypoints**: `repo.sh agents`, `msrtc.sh agents`, `.githooks/pre-commit` switch to calling unified kit; users don't learn new commands.
3. **Keep canonical `.agents/`**: no `.outrigger/` migration; only unify targets to `.agents/targets.json` schema 3.
4. **One repo at a time**: pilot first, then batch; rollback via git revert since lock and generated files are versioned.
5. **LSP/code indexes untouched**: OpenCode native LSP, `lsp-launch.sh`/`init-lsp-wrap.mjs`, Serena/CodeGraph remain as-is.

## Recommended Order

1. **AgentsKit itself**: complete `init/sync/check` and fixture tests.
2. **OpenDIADS or PolyOrch (pilot)**: compare `adopt --check` with current output; align via `sync --dry-run --diff`; switch entrypoint.
3. **ms_rtc + MediaServo**: verify P-mode and pre-commit across 3 worktrees using per-worktree `check` (the planned `--worktrees` flag is reserved and exits 2 today); ensure missing `.mcp.json` in `deck` is caught.
4. **MSRCS**: verify CodeBuddy render, nested read-only report, MCP checks.
5. **OmniLet**: decide whether to enable `project` target; unify MCP launcher or document intentional difference.
6. **ModuKit**: last; verify role rendering, qoder, 52 skills index/lint.

## Acceptance Criteria

- After migration, `agents-kit check` matches or is stricter than old gates with no unexpected generated diffs.
- Each repo references one shared implementation (dependency/cache/wheel/vendor); old forked scripts removed or reduced to thin entrypoints.
- `pre-commit` passes with `AGENTS_KIT_FORBID_DEV=1`.
- Worktree case: per-worktree `check` reports generated-layer inconsistency (planned `check --worktrees` flag remains reserved, exit 2 today).
- Docs updated: each repo's `AGENTS.md`/entry help documents the unified command.

## Rollback Strategy

- Tag/record commit before migration.
- If new kit output is wrong: restore old entrypoint invocation and `.agents/` generated files; `git checkout`; fix tests before retrying.
