# ADR-0007: OpenCode MCP Config Format Compatibility (V1/V2/JSONC)

- Status: Accepted (2026-12-21, user-adjudicated one by one)
- Related: [PROTOCOL.md](../../PROTOCOL.md), [docs/04-architecture.md](../04-architecture.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

OpenCode's current official MCP documentation uses the V2 shape: server names live under `mcp.servers.<name>`, disabled servers use `disabled: true`, and examples use `opencode.jsonc`. Existing consumer repositories and the current AgentsKit renderer use the V1 shape: server names sit directly under `mcp`, with `enabled`/`enabled: true` and local `type`. AgentsKit currently emits only V1 in `render_opencode_config()` (`agents_kit/mcp.py:660`) and parses only pure JSON.

## Decision

Adopt **dual format support** for OpenCode MCP configuration:

1. Support both V1 (`mcp.<name>`) and V2 (`mcp.servers.<name>`, `disabled` instead of `enabled`) in read/render/check paths.
2. Add a host-level policy `mcp_format: "auto" | "v1" | "v2"` (default `"auto"`). Existing config is detected from its structure; when no config exists, new projects default to current official V2.
3. Support reading JSONC (comments/trailing commas) for compatibility. Writing preserves pure JSON for `.json` targets; rewriting a `.jsonc` containing comments fails closed with a clear error until token-preserving editing exists, rather than silently destroying comments.
4. Keep V1 supported for existing repositories until a future explicit deprecation decision; do not force migration in this release.

Implementation and tests are tracked as part of the accepted v0.2 hardening batch; documentation in this ADR records the binding decision, while current README/PROTOCOL status accurately reflects what is implemented at each commit.

## Consequences

- Existing V1 repositories keep working; new repositories align with current OpenCode docs; explicit host policy removes ambiguity when auto-detection is insufficient.
- Two render/parse branches and JSONC fixtures must be tested on Linux/macOS/Windows.
- JSONC comment preservation is explicitly out of scope for now and fails safely instead of corrupting user files.
- Supersedes no prior ADR; it refines ADR-0003 (`.agents/` single source) for host-format evolution.

## Implementation status (2026-12-22)

Deferred/not implemented: the current OpenCode renderer remains V1-shaped (`mcp.<name>`) and reads pure JSON only; `mcp_format`, V2/JSONC handling and their tests are still tracked in `.agents/memorys/backlog.md`. This ADR records the accepted direction, not current behavior.
