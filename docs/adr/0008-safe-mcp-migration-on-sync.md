# ADR-0008: Safe MCP Migration on First Sync

- Status: Accepted (2026-12-21, user-adjudicated one by one)
- Related: [docs/adr/0007-opencode-mcp-format-compatibility.md](0007-opencode-mcp-format-compatibility.md), [PROTOCOL.md](../../PROTOCOL.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

`sync` currently replaces the entire generated `mcp`/`mcpServers` block from `.agents/mcp.json` (`agents_kit/mcp.py:670-699`). Existing repositories may have unmanaged custom MCP entries only in `.opencode/opencode.json` or root `.mcp.json` (for example `qt-docs`); the first `sync` could silently delete them. Ruler defaults to MCP merge because it gitignores generated files; AgentsKit commits generated files and treats `.agents/` as the single source of truth, so merging unmanaged entries into generated output would create a hidden second source.

## Decision

Adopt **fail-closed generation with explicit import**:

1. Before writing, `sync` compares existing `.opencode/opencode.json` `mcp` entries and `.mcp.json` `mcpServers` entries against the effective `.agents/mcp.json` selection. If unmanaged server names exist, `sync` exits 2, lists them, and prints actionable import/force guidance instead of overwriting.
2. Provide an explicit import path (e.g. `adopt --from-opencode` / `adopt --from-mcp`, or equivalent `adopt` import flags) that records existing entries into `.agents/mcp.json` using schema 2 fields (`enabled`, `type`, `command`, `args`, `url`, `env`, etc.), preserving custom servers.
3. Only an explicit `sync --force` may overwrite unmanaged existing entries; default remains fail-closed.
4. Non-MCP keys in opencode config remain preserved; `.agents/mcp.local.json` is never imported or rendered.

Implementation and tests are tracked in the accepted v0.2 hardening batch; documentation here records the binding decision while current code remains under the previous behavior until landed.

## Consequences

- No silent deletion of existing custom MCP servers; migration requires a deliberate, reviewable step.
- Existing repositories may fail their first `sync` once, with clear instructions; stale entries must be removed or explicitly force-overwritten.
- Import mapping and `--force` behavior need tests for V1/V2 opencode shapes, remote entries, env handling, and legacy schema inputs.

## Implementation status (2026-12-23)

Implemented: `sync` / `workspace sync` detect unmanaged server names in existing `.mcp.json` `mcpServers` and OpenCode `mcp`/`mcp.servers`, fail closed with exit 2 listing file/names unless `--force` is passed; `adopt --from-mcp` / `adopt --from-opencode` (plan by default, `--write` to apply) import unmanaged existing entries into `.agents/mcp.json` as schema 2 fields (`enabled`/`type`/`command`/`args`/`url`/`env`), skipping catalog built-ins and already-managed config entries, preserving existing source-of-truth configuration, and never importing `.agents/mcp.local.json`. `sync --force` overwrites unmanaged entries; non-MCP keys remain preserved. Tests cover fail-closed default, force overwrite, V1/V2 import, remote/env/disabled mapping, source conflicts, missing files, and post-import `sync`/`check` (`tests/test_mcp_migration.py`).
