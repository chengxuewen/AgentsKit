# Team Packs (Expert Teams)

Declarative expert-team presets (`.agents/teams/<team>.md`, 10 core teams; single authoring source, assembled into logical `packs/teams/` assets at release build) that compose role cards from `.agents/agents/` into an orchestrated workflow.

## Frontmatter

```yaml
---
name: feature-delivery-team
description: What the team delivers and when to use it.
mode: primary
lead: tech-lead
members: [planner, architect, tdd-guide, code-reviewer]
skills: [brainstorming, writing-plans, test-driven-development]
when_not_to_use: "Single-file trivial edits or tasks one specialist can finish alone."
max_rounds: 2
stop_conditions: [ambiguous requirements, unapproved architecture changes, repeated verification failure]
handoff: "lead-mediated summary with evidence and open issues"
deliverables: [approved plan, implemented slices, review verdict, verification evidence]
model: inherit
---
```

Rules:
- `lead` and every entry in `members` must reference an existing role in `.agents/agents/`.
- `skills` must reference skills that exist in `.agents/skills/`.
- Team definitions are declarative orchestration metadata; they do not create network services, daemons or host-specific team objects. Hosts may render them as orchestration instructions or separate agents once adapters support it.
- Optional metadata: `when_not_to_use`, `max_rounds`, `stop_conditions`, `handoff` and `deliverables` describe when to stop, how the lead consolidates and what the team returns.
- The lead coordinates and summarizes; it does not simulate absent specialists or bypass read-only/write restrictions.

## Catalog

| Team | Lead | Members | Use for |
|---|---|---|---|
| `feature-delivery-team` | `tech-lead` | planner, architect, tdd-guide, code-reviewer, security-reviewer, e2e-runner, doc-updater | End-to-end feature/product delivery: spec, API/UI boundaries, incremental slices, review, browser checks and release readiness |
| `debugging-response-team` | `tech-lead` | researcher, build-error-resolver, code-reviewer, e2e-runner, security-reviewer | Complex bugs/outages and repeated fix failures |
| `code-review-board` | `review-lead` | architect, code-reviewer, security-reviewer, performance-reviewer, doc-reviewer | Multi-perspective pre-merge review |
| `security-audit-team` | `security-reviewer` | researcher, code-reviewer, api-designer, e2e-runner, release-reviewer | Release/diff security audit with exploitability focus |
| `release-readiness-team` | `release-reviewer` | code-reviewer, security-reviewer, e2e-runner, performance-reviewer, doc-reviewer | Go/no-go release assessment |
| `docs-governance-team` | `doc-reviewer` | architect, researcher, doc-updater, code-reviewer | Docs/decisions/memory/agent-system consistency audit |
| `ui-design-team` | `design-lead` | architect, frontend-engineer, design-reviewer, accessibility-reviewer, performance-reviewer, code-reviewer | Anti-template UI: explore/define/deliver, screenshot-only review/scoring and browser verification |
| `architecture-review-team` | `review-lead` | architect, api-designer, code-reviewer, security-reviewer, doc-reviewer, performance-reviewer | Architecture/ADR/design review before major implementation |
| `migration-team` | `tech-lead` | architect, planner, tdd-guide, code-reviewer, e2e-runner, release-reviewer, doc-updater | Deprecation, schema, dependency or system migrations |
| `incident-postmortem-team` | `tech-lead` | researcher, sre-reviewer, build-error-resolver, code-reviewer, security-reviewer, e2e-runner, doc-updater | Incident and failed-session postmortems with preventive actions |

## Team vs Subagent vs Skill

Default to a **skill** for in-process procedures; use a **subagent** for isolated context, independent review or parallel work that reports back; use a **team** only when multiple perspectives need to challenge each other or coordinate across phases (reviews, incident diagnosis, architecture decisions). Do not use teams for routine sweeps, CI jobs or trivial tasks; keep teams small (usually 3-6 roles) and stop at `max_rounds`/stop conditions.
