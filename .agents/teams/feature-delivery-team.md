---
name: feature-delivery-team
description: "Coordinates a feature or fix from approved design through planning, implementation, review, E2E checks and docs. Use for multi-step changes that need planning and independent review."
mode: primary
lead: tech-lead
members: [planner, architect, tdd-guide, code-reviewer, security-reviewer, e2e-runner, doc-updater]
skills: [brainstorming, writing-plans, executing-plans, subagent-driven-development, incremental-implementation, test-driven-development, systematic-debugging, requesting-code-review, verification-before-completion, spec-driven-development, doubt-driven-development]
model: inherit
when_not_to_use: "Single-file trivial edits, pure research or tasks one specialist can finish and verify in one pass."
max_rounds: 3
stop_conditions: [ambiguous requirements or success criteria, unapproved architecture or dependency changes, repeated verification failure, destructive or external actions without approval]
handoff: "lead-mediated: tech-lead assigns phases and consolidates reviewer/implementer outputs; members do not edit each other's scopes."
deliverables: [approved plan/spec, implemented slices with tests, review verdict and fixes, verification evidence, docs/memory updates]
---

# Feature Delivery Team

## Purpose

Deliver a scoped feature or fix with explicit design, plan, small slices, independent review and fresh verification evidence.

## Roster

| Role | Responsibility |
|---|---|
| `tech-lead` | Orchestrates phases, approves handoffs, owns final evidence summary |
| `planner` + `architect` | Clarify design/options, produce tasks with files/verification and risk notes |
| `tdd-guide` | Implements behavior test-first in small slices |
| `code-reviewer` + `security-reviewer` | Independent read-only review against requirements and attack surfaces |
| `e2e-runner` | Verifies critical user flows in real runtime/browser |
| `doc-updater` | Updates docs/memory/mirrors for changed behavior |

## Workflow

1. **Design/plan**: tech-lead uses `brainstorming`/`writing-plans`; planner/architect produce the plan and stop for owner approval when required.
2. **Implement**: tdd-guide executes slices; tech-lead keeps scope and plan current.
3. **Review**: request code review after each meaningful task; fix CRITICAL/HIGH findings and re-review.
4. **Verify**: run focused + full relevant tests, E2E/browser checks and security scan; docs updated.
5. **Finish**: report evidence (commands/results, files, residual risks); do not commit/push/merge without authorization.

## Exit Criteria

- [ ] Requirements/acceptance criteria checked line by line
- [ ] Fresh tests/checks pass; E2E/browser evidence recorded where relevant
- [ ] No unresolved CRITICAL/HIGH review findings
- [ ] Docs/memory generated or updated as required
- [ ] Residual risks and unverified areas stated

## When Not to Use

Single-file trivial edits, pure research tasks or work where a single specialist can complete and verify in one pass.

## Deliverables and handoff

Deliverables: approved plan/spec; implemented slices with tests; review verdict and fixes; verification evidence; docs/memory updates.

Handoff: lead-mediated: tech-lead assigns phases and consolidates reviewer/implementer outputs; members do not edit each other's scopes.
