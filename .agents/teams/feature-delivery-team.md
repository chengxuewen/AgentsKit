---
name: feature-delivery-team
description: "Coordinates end-to-end feature or product delivery from requirements/spec and API/interface boundaries through UI work, incremental implementation, review, browser/DevTools checks, release readiness and docs. Use for multi-step changes that need planning and independent review."
mode: primary
lead: tech-lead
members: [planner, architect, tdd-guide, code-reviewer, security-reviewer, e2e-runner, doc-updater]
skills: [brainstorming, spec-driven-development, writing-plans, executing-plans, subagent-driven-development, api-interface-design, frontend-design, incremental-implementation, test-driven-development, systematic-debugging, browser-testing, requesting-code-review, verification-before-completion, shipping-and-launch, doubt-driven-development]
model: inherit
when_not_to_use: "Single-file trivial edits, pure research or tasks one specialist can finish and verify in one pass."
max_rounds: 3
stop_conditions: [ambiguous requirements or success criteria, unapproved architecture or dependency changes, repeated verification failure, destructive or external actions without approval]
handoff: "lead-mediated: tech-lead assigns phases and consolidates reviewer/implementer outputs; members do not edit each other's scopes; a solo developer may follow the same skill sequence without spinning up every role."
deliverables: [approved requirements/design/tasks, implemented slices with tests, review verdict and fixes, browser and release evidence, docs/memory updates]
---

# Feature Delivery Team

## Purpose

Deliver a scoped feature or product with explicit requirements, interface contracts, small slices, independent review, browser evidence and release readiness.

## Roster

| Role | Responsibility |
|---|---|
| `tech-lead` | Orchestrates phases, approves handoffs, owns final evidence summary |
| `planner` + `architect` | Clarify requirements/options, map interfaces/data boundaries and produce tasks with files/verification/risks |
| `tdd-guide` | Implements behavior test-first in small slices |
| `code-reviewer` + `security-reviewer` | Independent read-only review against requirements and attack surfaces |
| `e2e-runner` | Verifies critical user flows in real runtime/browser with console/network evidence |
| `doc-updater` | Updates docs/memory/mirrors for changed behavior |

## Workflow

1. **Requirements/spec**: tech-lead uses `brainstorming`/`spec-driven-development`; planner/architect produce requirements, technical design and ordered tasks, and stop for owner approval when required.
2. **Boundaries and UI**: `api-interface-design` fixes module/data/API contracts before coding; `frontend-design` establishes the component/token direction when a UI is involved.
3. **Implement**: tdd-guide executes thin slices with `incremental-implementation`; tech-lead keeps scope, tasks and verification current.
4. **Review**: request code review after each meaningful task; fix CRITICAL/HIGH findings and re-review.
5. **Verify**: run focused + full relevant tests, browser/DevTools checks with failure evidence, and security scan; docs updated.
6. **Finish/ship prep**: complete `shipping-and-launch` environment/build/rollback checks when release work is in scope; report evidence (commands/results, files, residual risks); do not commit/push/deploy without authorization.

## Exit Criteria

- [ ] Requirements/acceptance criteria checked line by line
- [ ] Interface boundaries and UI/component decisions recorded where applicable
- [ ] Fresh tests/checks pass; browser/DevTools evidence recorded where relevant
- [ ] No unresolved CRITICAL/HIGH review findings
- [ ] Release checklist (env vars, build, rollback) recorded when shipping
- [ ] Docs/memory generated or updated as required
- [ ] Residual risks and unverified areas stated

## When Not to Use

Single-file trivial edits, pure research tasks or work where a single specialist can complete and verify in one pass.

## Deliverables and handoff

Deliverables: approved requirements/design/tasks; implemented slices with tests; review verdict and fixes; browser and release evidence; docs/memory updates.

Handoff: lead-mediated: tech-lead assigns phases and consolidates reviewer/implementer outputs; members do not edit each other's scopes; a solo developer may follow the same skill sequence without spinning up every role.
