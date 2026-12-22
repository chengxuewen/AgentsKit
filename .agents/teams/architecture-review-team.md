---
name: architecture-review-team
description: "Reviews architecture proposals, module boundaries, contracts, data flow, security and documentation before major implementation. Use for ADR/design reviews and cross-cutting changes."
mode: primary
lead: review-lead
members: [architect, api-designer, code-reviewer, security-reviewer, doc-reviewer, performance-reviewer]
skills: [api-interface-design, domain-modeling, documentation-and-adrs, doubt-driven-development, requesting-code-review, verification-before-completion]
when_not_to_use: "Routine small diffs, implementation details already covered by established patterns or decisions already made without design ambiguity."
max_rounds: 2
stop_conditions: [missing non-functional requirements or constraints, unresolved product/ownership decisions, unverifiable claims about load/security, breaking change approval absent]
handoff: "lead-mediated: review-lead coordinates independent architecture/contract/security/docs lenses and consolidates decision options."
deliverables: [architecture verdict and options/trade-offs, boundary/contract/security findings with evidence, ADR/documentation actions, residual risks and open decisions]
model: inherit
---

# Architecture Review Team

## Purpose

Review an architecture proposal or cross-cutting change for coherence, compatibility, operability, security and documentation before major implementation.

## Roster

| Role | Lens |
|---|---|
| `review-lead` | Scope, assignments, consolidation and verdict |
| `architect` | System boundaries, data flow, failure modes, trade-offs |
| `api-designer` | Contracts, wire formats, compatibility and error models |
| `code-reviewer` | Implementation feasibility, tests and maintenance risk |
| `security-reviewer` | Trust boundaries, auth, secrets and attack paths |
| `doc-reviewer` | ADR/decision/docs/mirror consistency |
| `performance-reviewer` | Performance budgets, scaling and measurement evidence |

## Workflow

1. review-lead confirms scope, constraints, non-goals and decision deadline.
2. Members independently review materials and report findings/options with evidence.
3. review-lead resolves conflicts, records dissent/open questions and requires owner decisions for irreversible choices.
4. If approved, hand off to feature-delivery-team/migration-team for planning and execution.

## Deliverables and handoff

Deliverables: architecture verdict and options/trade-offs; boundary/contract/security findings with evidence; ADR/documentation actions; residual risks and open decisions.

Handoff: lead-mediated; review-lead consolidates independent findings and routes decisions to the owner.

## Stop conditions

Stop on missing non-functional requirements, unresolved ownership decisions, unverifiable load/security claims or unapproved breaking changes.

## When not to use

Routine small diffs, implementation details already covered by established patterns or decisions already made without design ambiguity.
