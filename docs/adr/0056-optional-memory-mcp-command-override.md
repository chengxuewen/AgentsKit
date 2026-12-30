# ADR-0056: Optional Memory MCP Command Override

- Status: Accepted (2026-12-30; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0027](0027-minimal-memory-backend-integration.md), [ADR-0045](0045-memory-mcp-server-naming.md)

## Context

Projects that manage external memory tools through a project-local environment (for example pixi) cannot rely on `basic-memory` or `reme` being on the host PATH. The generated memory MCP entry currently fixes the command and argv (`basic-memory mcp`, `reme start ...`, or the Python sidecar command), so a project cannot route it through its existing launcher without editing generated files or installing the tool globally.

## Decision

1. Add an optional `command` field to the `targets.json` `memory` object: a non-empty list of non-empty, single-line strings (`[executable, arg...]`). The string shorthand and omitted `command` preserve existing behavior.
2. When `command` is set, `memory_mcp_entry` uses it as the full argv for the generated memory MCP server; backend-specific environment variables are preserved (for example `BASIC_MEMORY_*`), and `requires` is empty because availability is owned by the explicit command. The `basic-memory` environment also sets `FASTMCP_CHECK_FOR_UPDATES=off` so offline/restricted proxy hosts do not fail on startup update checks.
3. `status --json` exposes `config.memory.command`; `memory_mcp_entry` keeps the same server name and read-only mirror behavior. Validation rejects non-list, empty, non-string, blank, or multi-line args with exit 2.

## Consequences

- Projects can launch memory backends through repository-local launchers (pixi tasks, wrappers) without global installs or hand-editing generated files.
- Existing projects and default `init --memory` output are unchanged; switching backends still uses one config edit plus `sync`.
- The command is a plain argv list (no shell interpretation); projects own launch/version provisioning and secret handling for custom commands.
