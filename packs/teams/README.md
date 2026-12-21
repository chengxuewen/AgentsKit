# Team Packs (Expert Teams)

Declarative expert-team presets (`.agents/teams/<team>.md`) that compose role cards from `packs/agents/` into an orchestrated workflow.

## Frontmatter

```yaml
---
name: feature-delivery-team
description: What the team delivers and when to use it.
mode: primary
lead: tech-lead
members: [planner, architect, tdd-guide, code-reviewer]
skills: [brainstorming, writing-plans, test-driven-development]
model: inherit
---
```

Rules:
- `lead` and every entry in `members` must reference an existing role in `packs/agents/` or project `.agents/agents/`.
- `skills` must reference skills that exist in `packs/skills/` or project `.agents/skills/`.
- Team definitions are declarative orchestration metadata; they do not create network services, daemons or host-specific team objects. Hosts may render them as orchestration instructions or separate agents once adapters support it.
- The lead coordinates and summarizes; it does not simulate absent specialists or bypass read-only/write restrictions.

## Catalog

| Team | Lead | Members | Use for |
|---|---|---|---|
| `feature-delivery-team` | `tech-lead` | planner, architect, tdd-guide, code-reviewer, security-reviewer, e2e-runner, doc-updater | Multi-step features/fixes with design, review and verification |
| `debugging-response-team` | `tech-lead` | researcher, build-error-resolver, code-reviewer, e2e-runner, security-reviewer | Complex bugs/outages and repeated fix failures |
| `code-review-board` | `review-lead` | architect, code-reviewer, security-reviewer, performance-reviewer, doc-reviewer | Multi-perspective pre-merge review |
| `security-audit-team` | `security-reviewer` | researcher, code-reviewer, api-designer, e2e-runner, release-reviewer | Release/diff security audit with exploitability focus |
| `release-readiness-team` | `release-reviewer` | code-reviewer, security-reviewer, e2e-runner, performance-reviewer, doc-reviewer | Go/no-go release assessment |
| `docs-governance-team` | `doc-reviewer` | architect, researcher, doc-updater, code-reviewer | Docs/decisions/memory/agent-system consistency audit |
| `ui-design-team` | `design-lead` | architect, frontend-engineer, accessibility-reviewer, performance-reviewer, code-reviewer | UI direction, accessibility, implementation and browser verification |
