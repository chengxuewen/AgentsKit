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

## Implementation status (2026-12-22)

Deferred/not implemented: `sync` currently regenerates the generated `mcp`/`mcpServers` block from `.agents/mcp.json` while preserving non-MCP keys; fail-closed unmanaged-entry detection, `adopt --from-opencode`/`--from-mcp` and `sync --force` remain tracked in `.agents/memorys/backlog.md`.
