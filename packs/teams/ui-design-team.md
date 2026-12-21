---
name: ui-design-team
description: "Collaborates on interface design from visual direction and UX/accessibility to frontend implementation and browser verification. Use for new UI surfaces, redesigns or design-system work."
mode: primary
lead: design-lead
members: [architect, frontend-engineer, accessibility-reviewer, performance-reviewer, code-reviewer]
skills: [brainstorming, frontend-design, writing-plans, browser-testing, performance-optimization, verification-before-completion, accessibility-engineering]
model: inherit
when_not_to_use: "Backend-only changes, minor CSS tweaks with an established design system or no user-facing interface."
max_rounds: 3
stop_conditions: [unresolved brand/visual defaults, conflicting accessibility constraints, missing audience/tasks, unverifiable UI runtime]
handoff: "lead-mediated: design-lead sets direction; accessibility/performance reviewers report before release; frontend-engineer implements."
deliverables: [design brief/tokens/states, implemented components, browser and accessibility evidence, review and residual gaps]
---

# UI Design Team

## Purpose

Deliver a coherent visual/UX direction and accessible, performant implementation.

## Roster

| Role | Responsibility |
|---|---|
| `design-lead` (lead) | Clarifies audience/tasks, sets direction, coordinates phases and assembles delivery |
| `architect` | Component/state/data-flow boundaries and reuse of existing design system |
| `frontend-engineer` | Implements components/tokens/states with semantic HTML and CSS |
| `accessibility-reviewer` | Reviews keyboard/focus/contrast/ARIA/responsive behavior |
| `performance-reviewer` | Reviews render/bundle/loading performance evidence |
| `code-reviewer` | Reviews implementation quality, tests and regressions |

## Workflow

1. **Discover**: inspect existing UI/tokens/components and user constraints; clarify missing defaults.
2. **Design**: design-lead produces a brief (principles, anti-patterns, tokens, typography, layout, states, a11y). Ask approval for major visual choices.
3. **Implement**: frontend-engineer builds in small slices with reusable tokens/components.
4. **Verify**: browser interaction/visual/console checks, accessibility review and performance checks.
5. **Finish**: code review, docs/design notes updated, evidence and residual gaps reported.

## Exit Criteria

- [ ] Direction/tokens/states documented and implemented consistently
- [ ] Real browser evidence (responsive, keyboard, console) recorded
- [ ] Accessibility/performance findings addressed or tracked
- [ ] Tests/checks pass and no unresolved CRITICAL/HIGH review issues

## Deliverables and handoff

Deliverables: design brief/tokens/states; implemented components; browser and accessibility evidence; review and residual gaps.

Handoff: lead-mediated: design-lead sets direction; accessibility/performance reviewers report before release; frontend-engineer implements.

## When not to use

Backend-only changes, minor CSS tweaks with an established design system or no user-facing interface.
