# ADR-0045: Backend-Descriptive Default Memory MCP Server Names

- Status: Accepted (2026-12-28, owner-directed; amends ADR-0027)
- Related: [ADR-0026](0026-memory-architecture.md), [ADR-0027](0027-minimal-memory-backend-integration.md), [PROTOCOL.md](../../PROTOCOL.md), [docs/10-memory-architecture.md](../10-memory-architecture.md)

## Context

ADR-0027 made the derived memory MCP server name configurable through `memory.mcp_server` and defaulted it to the generic name `memory`. In host MCP panels only the server name is shown, so the generic default hides which backend is active (`basic-memory`, `reme` or `sqlite-fts5`). The owner adopted backend-descriptive default names of the form `local-memory-<backend>` so the panel is self-describing while keeping the logical memory role and backend switch flow unchanged.

## Decision

1. **Backend-derived default server name.** For MCP-capable memory backends, the default `memory.mcp_server` is `local-memory-<backend>`:
   - `basic-memory` -> `local-memory-basic-memory`
   - `reme` -> `local-memory-reme`
   - `sqlite-fts5` -> `local-memory-sqlite-fts5`
   This default applies both to the string shorthand (`"memory": "<backend>"`) and to an object omitting `mcp_server`.
2. **Explicit override preserved.** An explicit `memory.mcp_server` continues to win, subject to the existing simple-name, `.agents/mcp.json` collision and built-in catalog collision rules.
3. **Non-MCP and legacy fallback.** `markdown`, `none` and legacy omitted `memory` specs keep the neutral `memory` value internally because no MCP server is generated for them.
4. **Derived outputs and switching.** `sync` writes the derived server name into generated `.mcp.json` / `.opencode/opencode.json` and the `AGENTS.md` memory router. Switching backends by editing `memory` and running `sync` also renames the derived server; stale generated entries from the previous backend (including the legacy `memory` name) are cleaned up by the existing managed-server removal path. MCP tool names (`memory_search`, `memory_get`, `memory_status`, `memory_propose`) are unchanged because they are defined by the sidecar protocol, not the server name.
5. **Boundaries unchanged.** No new CLI command, no core memory engine, no change to cold canonical `.agents/memorys/*.md`, caches or workspace promotion semantics.

## Consequences

- Host MCP panels show the active memory backend directly in the server name without inspecting `targets.json` or `AGENTS.md`.
- Switching backend requires only the existing `memory` field edit plus `sync`; users who reference the default server name in host-specific overrides must use the new `local-memory-<backend>` name or set an explicit `mcp_server`.
- Legacy projects that do not set `mcp_server` pick up the new default on the next `sync`; `check` reports `MCP_DRIFT` until then. Old generated `memory` entries are removed on `sync`.
