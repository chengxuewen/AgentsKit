# ADR-0001: Do Not Launch Full AgentOutrigger; Converge on AgentsKit CLI

- Status: Accepted (2026-12)
- Related: [PROTOCOL.md](../../PROTOCOL.md), [docs/01-positioning.md](../01-positioning.md)

## Context

Read-only investigation covering local Orca, 6 connected remote servers, 7 active repos and the MediaServo submodule found:

- Existing `.agents/` single-source + gates cover ~70% of the proposed AgentOutrigger capabilities;
- Project work uses OpenCode only; no project-level `.claude/`, `.cursorrules`, `.codex/`; existing `forbidden_paths` ban `.claude/skills` and `.cursor/skills`;
- Real pain points are 6 forked generator implementations, target schema/MCP launcher drift, and ms_rtc worktree memory/generated-file drift;
- Basic Memory, mcphub/Argus and lsp-cli are not installed; no concurrency evidence for SQLite locks/leases/audit.

## Decision

Do not build the full AgentOutrigger control plane (memory engine, MCP gateway, LSP bridge, TUI/WebUI, leases). Converge on **AgentsKit**: a Python stdlib CLI focused on `.agents/` template distribution, deterministic rendering, read-only gates and explicit upgrades.

## Consequences

- Scope shrinks dramatically; can ship quickly and replace forked scripts;
- Shared memory/gateway/multi-agent rendering from the old design are deferred until real need appears;
- Naming/docs unified as AgentsKit to avoid service/control-plane misreading.
