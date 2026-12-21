# ADR-0003: Keep `.agents/` as the Single Source of Truth

- Status: Accepted (2026-12)
- Related: [PROTOCOL.md](../../PROTOCOL.md)

## Context

Consumer repos (ModuKit, OpenDIADS, PolyOrch, MSRCS, OmniLet, MediaServo/ms_rtc) already organize rules/skills/agents/memorys/mcp.json under `.agents/`; OpenCode reads `.agents/skills` and `instructions[]` natively. The original proposal added a new `.outrigger/` tree and migration.

## Decision

- Keep `.agents/` as the only canonical source;
- Do not introduce `.outrigger/` or a second config tree;
- Unify target declarations in `.agents/targets.json` schema 3 (`hosts[]`), reading legacy paths/schemas during migration;
- Keep existing generated filenames and markers (AGENTS.md, SKILL.md, CONSTRAINTS.md, .mcp.json, .opencode/*).

## Consequences

- Low migration cost; existing OpenCode/gate/doc references mostly unchanged;
- Must clearly separate canonical `.agents/` from generated layers;
- Legacy target locations need `adopt` unification to avoid long-lived duplicates.
