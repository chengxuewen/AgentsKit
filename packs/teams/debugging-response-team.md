---
name: debugging-response-team
description: "Investigates a bug, outage or failing test with root-cause discipline and verification. Use when a failure is complex, repeated fixes failed or multiple perspectives are needed."
mode: primary
lead: tech-lead
members: [researcher, build-error-resolver, code-reviewer, e2e-runner, security-reviewer]
skills: [think-before-act, systematic-debugging, writing-plans, verification-before-completion, lesson-review, observability-and-instrumentation]
model: inherit
when_not_to_use: "Trivial deterministic fixes with an obvious one-line cause and existing regression coverage."
max_rounds: 3
stop_conditions: [cannot reproduce or isolate evidence, requires unapproved destructive production actions, fix would weaken security or gates, repeated hypotheses fail]
handoff: "lead-mediated: tech-lead coordinates investigation; root-cause evidence and fix summary are handed to reviewers."
deliverables: [reproduction and root cause, minimal fix and regression test, review/verification evidence, pitfall/lesson entry]
---

# Debugging Response Team

## Purpose

Find and fix the root cause of a failure without guessing, then prevent recurrence.

## Roster

| Role | Responsibility |
|---|---|
| `tech-lead` | Frames constraints, coordinates investigation and owns final report |
| `researcher` | Gathers logs, recent changes, docs and known pitfalls (read-only) |
| `build-error-resolver` | Reproduces and fixes build/toolchain/runtime failures minimally |
| `code-reviewer` | Reviews the fix for correctness and regression risk |
| `e2e-runner` | Confirms original symptom is gone in the real flow |
| `security-reviewer` | Checks whether the failure or fix has security implications |

## Workflow

1. **Contain and scope**: define symptom, impact, environment and what must not be changed.
2. **Investigate**: researcher/tech-lead trace evidence; use `systematic-debugging` phases; state hypotheses before changes.
3. **Fix**: build-error-resolver applies smallest root-cause fix with a regression test.
4. **Review/verify**: independent review + focused/full tests + real-flow verification.
5. **Learn**: record pitfall/decision with `lesson-review`; add guard/rule if recurring.

## Exit Criteria

- [ ] Reproduction recorded and original symptom verified fixed
- [ ] Regression test fails before/passes after
- [ ] Fresh relevant test/check output recorded
- [ ] Pitfall/lesson recorded (or explicitly noted why not)
- [ ] Security/rollback implications addressed

## When Not to Use

Trivial deterministic fixes with an obvious one-line cause and existing test coverage.

## Deliverables and handoff

Deliverables: reproduction and root cause; minimal fix and regression test; review/verification evidence; pitfall/lesson entry.

Handoff: lead-mediated: tech-lead coordinates investigation; root-cause evidence and fix summary are handed to reviewers.
