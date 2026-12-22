# ADR-0011: Cross-Platform Launcher Semantic Consistency with Platform Warning

- Status: Accepted (2026-12-21, user-adjudicated one by one)
- Related: [docs/adr/0010-launcher-catalog-snapshot-separation.md](0010-launcher-catalog-snapshot-separation.md), [docs/adr/0007-opencode-mcp-format-compatibility.md](0007-opencode-mcp-format-compatibility.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

Generated MCP configs currently use the current OS's launcher wrapper: POSIX `scripts/agents/mcp-launch.sh` vs Windows `cmd /c scripts\agents\mcp-launch.cmd`. Because generated files are committed, switching OS in a shared repo or running a cross-platform CI matrix makes `check` report `MCP_DRIFT` for a merely platform-specific wrapper representation, while accepting foreign wrappers silently would hide that the current machine cannot execute them.

## Decision

Adopt **semantic equivalence with explicit platform warning**:

1. `check`/drift normalizes recognized POSIX/Windows launcher wrapper representations for the same configured launcher/server to the same logical target; equivalent forms do not raise `MCP_DRIFT`.
2. If the committed wrapper form does not match the current OS, `check` and `mcp status`/`status` emit a clear non-failing warning (e.g. `MCP_WRAPPER_PLATFORM`) telling the user to run `sync` on this OS before launching.
3. `sync` continues to render the native wrapper form for the current OS; platform-specific wrappers (`.sh`/`.cmd`) remain generated/equivalent assets.
4. Tests cover both directions (POSIX config checked on Windows => warning/no drift; Windows config checked on POSIX => warning/no drift; native form => clean) and custom command overrides stay untouched.

Implementation and tests are tracked in the accepted v0.2 hardening batch; current strict current-OS behavior remains until landed.

## Consequences

- Cross-OS repos and CI matrices no longer fail on false drift while still making runtime readiness visible.
- Users may ignore the warning; docs must state clearly that warnings mean "run `sync` on this OS before launching".
- Requires careful normalization rules so real command drift (wrong server, wrong launcher path, missing wrapper) is still detected as `MCP_DRIFT`.

## Implementation status (2026-12-22)

Deferred/not implemented: generated configs still render the current-OS wrapper form and `check` does not yet normalize POSIX/Windows wrapper forms or emit an `MCP_WRAPPER_PLATFORM` warning. Tracked in `.agents/memorys/backlog.md`.
