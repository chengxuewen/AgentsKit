# Agent Role Packs

Role card presets (`.agents/agents/<role>.md`, 27 core roles; single authoring source, assembled into logical `packs/agents/` assets at release build). Teams under `.agents/teams/` compose these roles via `lead` and `members`. Each role body includes `Output format`, `Stop conditions and obstacles` and `When not to use` sections.

## Frontmatter

```yaml
---
name: code-reviewer
description: What the role does and when to use it.
mode: subagent          # primary | subagent
read_only: true         # true roles must deny edit/write/execution tools
tools: [read, grep, glob]
skills: [requesting-code-review, code-simplification]
model: inherit
---
```

AgentsKit maps tools/permissions per host during rendering. Read-only roles must never receive edit/write/shell or execution MCP tools that could bypass restrictions. Every skill referenced by a role must exist under `.agents/skills/` (or another project skill directory declared in the manifest). Each role body defines a structured output contract, stop conditions/obstacles and when not to use it so main sessions can consume results and know when to stop.

## Catalog

| Role | Mode | Access | Purpose |
|---|---|---|---|
| `tech-lead` | primary | write | Orchestrate feature delivery from plan to verification |
| `review-lead` | primary | read-only | Consolidate multi-perspective review verdicts |
| `design-lead` | primary | write | Own UI direction/taste and orchestrate explore/define/deliver |
| `design-reviewer` | subagent | read-only | Screenshot-only independent visual review/scoring |
| `planner` | subagent | read-only | Produce bite-sized implementation plans |
| `architect` | subagent | read-only | Architecture/system design and trade-offs |
| `researcher` | subagent | read-only | Evidence gathering and source comparison |
| `api-designer` | subagent | read-only | Contract-first API/protocol design |
| `tdd-guide` | subagent | write | Test-first implementation guidance |
| `code-reviewer` | subagent | read-only | General correctness/quality review |
| `security-reviewer` | subagent | read-only | Security and trust-boundary review |
| `performance-reviewer` | subagent | read-only | Performance evidence and risk review |
| `doc-reviewer` | subagent | read-only | Documentation/decision consistency review |
| `doc-updater` | subagent | write | Apply confirmed docs/memory updates |
| `build-error-resolver` | subagent | write | Fix build/toolchain failures at root cause |
| `e2e-runner` | subagent | write | Real-flow/browser E2E verification |
| `refactor-cleaner` | subagent | write | Behavior-preserving simplification |
| `frontend-engineer` | subagent | write | Accessible performant UI implementation |
| `accessibility-reviewer` | subagent | read-only | Accessibility/a11y review |
| `release-reviewer` | subagent | read-only | Release readiness and rollback review |
| `python-reviewer` | subagent | read-only | Python-specific code review |
| `rust-reviewer` | subagent | read-only | Rust-specific code review |
| `typescript-reviewer` | subagent | read-only | TypeScript/JavaScript review |
| `cpp-reviewer` | subagent | read-only | C/C++-specific review |
| `go-reviewer` | subagent | read-only | Go-specific review |
| `test-engineer` | subagent | write | Test strategy, coverage and regression design |
| `sre-reviewer` | subagent | read-only | Reliability, observability, rollout and rollback review |
