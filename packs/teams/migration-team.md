---
name: migration-team
description: "Plans and executes deprecation, schema, dependency or system migrations with compatibility windows, staged rollout, rollback and verification. Use when replacing/removing an existing surface or moving data."
mode: primary
lead: tech-lead
members: [architect, planner, tdd-guide, code-reviewer, e2e-runner, release-reviewer, doc-updater]
skills: [deprecation-and-migration, documentation-and-adrs, writing-plans, incremental-implementation, test-driven-development, requesting-code-review, shipping-and-launch, verification-before-completion]
when_not_to_use: "Routine feature additions that do not replace/remove existing surfaces or data; single-step dependency bump with no compatibility impact."
max_rounds: 3
stop_conditions: [dependency inventory or data ownership unknown, destructive migration lacks backup/rollback approval, compatibility window unclear, usage telemetry/verification plan missing]
handoff: "lead-mediated: tech-lead coordinates phased migration; reviewers and docs verify each phase before removal of old paths."
deliverables: [dependency/impact inventory, phased migration and compatibility plan, migration/rollback evidence, docs/changelog/runbook updates, cleanup checklist]
model: inherit
---

# Migration Team

## Purpose

Move code, data, dependencies or APIs from old to new safely with measurable usage, compatibility windows and rollback/cleanup.

## Roster

| Role | Responsibility |
|---|---|
| `tech-lead` | Owns phases, approvals, evidence and migration scope |
| `architect` | Target design, boundaries and compatibility strategy |
| `planner` | Ordered tasks, dependencies, risks and acceptance criteria |
| `tdd-guide` | Implements compatibility paths and tests in slices |
| `code-reviewer` | Review correctness/regressions and feature/flag hygiene |
| `e2e-runner` | Verifies migrated critical flows and data-visible behavior |
| `release-reviewer` | Rollback/launch/observability readiness |
| `doc-updater` | Migration guide, ADR, changelog and memory updates |

## Workflow

1. Inventory old surface consumers/data; define replacement and success criteria.
2. Choose strategy (expand-contract, versioning, dual-run, flags) and document ADR/plan.
3. Migrate in small verified slices; measure old-path usage; test old/new compatibility.
4. Verify data integrity and E2E flows; obtain approval before removing old paths.
5. Remove dead code/flags in a dedicated cleanup change; update docs/memory and report evidence.

## Deliverables and handoff

Deliverables: dependency/impact inventory; phased migration and compatibility plan; migration/rollback evidence; docs/changelog/runbook updates; cleanup checklist.

Handoff: lead-mediated; tech-lead coordinates phases and consolidates verification before any destructive/cleanup step.

## Stop conditions

Stop if dependency inventory/data ownership is unknown, destructive migration lacks backup/rollback approval, compatibility window is unclear or usage telemetry/verification plan is missing.

## When not to use

Routine feature additions that do not replace/remove existing surfaces or data; single-step dependency bump with no compatibility impact.
