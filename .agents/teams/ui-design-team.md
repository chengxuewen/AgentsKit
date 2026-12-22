---
name: ui-design-team
description: "Collaborates on anti-template UI design through divergent style exploration, screenshot-only independent review/scoring, frontend implementation and browser verification. Use for new UI surfaces, redesigns or design-system work."
mode: primary
lead: design-lead
members: [architect, frontend-engineer, design-reviewer, accessibility-reviewer, performance-reviewer, code-reviewer]
skills: [brainstorming, frontend-design, writing-plans, browser-testing, performance-optimization, verification-before-completion, accessibility-engineering]
model: inherit
when_not_to_use: "Backend-only changes, minor CSS tweaks with an established design system or no user-facing interface."
max_rounds: 3
stop_conditions: [unresolved brand/visual defaults, conflicting accessibility constraints, missing audience/tasks, unverifiable UI runtime, screenshot review unavailable or score stalled below threshold]
handoff: "lead-mediated: design-lead owns direction/taste; design-reviewer reviews only screenshots and scores iterations; accessibility/performance reviewers report before release; frontend-engineer implements."
deliverables: [style territory comparison, design brief/tokens/states, implemented components, screenshot-only review score history, browser/accessibility/performance evidence, residual gaps]
---

# UI Design Team

## Purpose

Deliver a distinctive, coherent anti-template visual/UX direction and accessible, performant implementation. The human/lead owns direction and taste; AI explores options and implements.

## Roster

| Role | Responsibility |
|---|---|
| `design-lead` (lead) | Clarifies audience/tasks, chooses/approves direction with human, coordinates phases and assembles delivery |
| `architect` | Component/state/data-flow boundaries and reuse of existing design system |
| `frontend-engineer` | Implements components/tokens/states, captures screenshots and applies subtractive polish |
| `design-reviewer` | Independent read-only reviewer; uses screenshots + brief only to score iterations and recommend fixes |
| `accessibility-reviewer` | Reviews keyboard/focus/contrast/ARIA/responsive behavior |
| `performance-reviewer` | Reviews render/bundle/loading and media/motion performance evidence |
| `code-reviewer` | Reviews implementation quality, tests and regressions |

## Workflow

1. **Explore (diverge)**: inspect existing UI/tokens/components and user constraints; design-lead + architect produce 3 distinct style territories with references, anti-patterns and trade-offs; the human chooses/approves a direction.
2. **Define**: design-lead turns the chosen direction into a brief (principles, anti-patterns, tokens, typography, layout, states, a11y, imagery/motion constraints). Reject generic AI-template defaults.
3. **Implement**: frontend-engineer builds in small slices with reusable tokens/components and captures desktop/mobile/key-state screenshots via `browser-testing`.
4. **Independent review loop**: design-reviewer receives only the brief + screenshots, scores 1-5 across hierarchy/composition/typography/color-material/product-specificity/imagery-motion, and returns top fixes; implement, re-screenshot and re-score until pass (average >=4, no dimension <=2, max 3 rounds).
5. **Deliver (polish)**: subtract redundant elements, add only purposeful product-specific imagery/motion/atmosphere, remove AI-template tells; run accessibility/performance/code reviews and final browser evidence. Ask the human for final taste approval.
6. **Finish**: docs/design notes updated, score history/evidence and residual gaps reported.

## Exit Criteria

- [ ] Three style territories explored and a direction chosen/approved by the human
- [ ] Direction/tokens/states documented and implemented consistently
- [ ] Independent screenshot-only review recorded (scores, fixes, pass/stop rationale)
- [ ] Redundant elements subtracted; imagery/motion purposeful; AI-template tells addressed
- [ ] Real browser evidence (responsive, keyboard, console, before/after screenshots) recorded
- [ ] Accessibility/performance findings addressed or tracked
- [ ] Tests/checks pass and no unresolved CRITICAL/HIGH review issues

## Deliverables and handoff

Deliverables: style territory comparison; design brief/tokens/states; implemented components; screenshot-only review score history; browser/accessibility/performance evidence; residual gaps.

Handoff: lead-mediated: design-lead owns direction/taste; design-reviewer reviews only screenshots and scores iterations; accessibility/performance reviewers report before release; frontend-engineer implements.

## When not to use

Backend-only changes, minor CSS tweaks with an established design system or no user-facing interface.
