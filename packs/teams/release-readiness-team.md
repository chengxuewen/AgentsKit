---
name: release-readiness-team
description: "Evaluates whether a release candidate is ready: CI gates, tests, security, performance, docs/changelog and rollback. Use before tagging, publishing or merging a release branch."
mode: primary
lead: release-reviewer
members: [code-reviewer, security-reviewer, e2e-runner, performance-reviewer, doc-reviewer]
skills: [ci-cd-automation, security-hardening, performance-optimization, verification-before-completion, requesting-code-review, doc-audit, shipping-and-launch, observability-and-instrumentation, deprecation-and-migration]
model: inherit
when_not_to_use: "Pre-implementation design, routine per-change review or release work with no candidate revision."
max_rounds: 2
stop_conditions: [missing or stale CI/artifact evidence, unaccepted CRITICAL/HIGH security/correctness blocker, no rollback/migration plan, publish authority absent]
handoff: "lead-mediated: release-reviewer requests evidence from each lens and produces one GO/NO-GO verdict."
deliverables: [GO/NO-GO verdict, gate checklist with commands/artifacts, blockers vs accepted follow-ups, rollback/migration and monitoring readiness]
---

# Release Readiness Team

## Purpose

Produce a go/no-go readiness assessment with explicit blockers and residual risk.

## Roster

| Role | Check |
|---|---|
| `release-reviewer` (lead) | Overall gates, version/changelog, artifact and rollback plan |
| `code-reviewer` | Open critical changes/regressions and test evidence |
| `security-reviewer` | Secrets, dependency advisories, release security posture |
| `e2e-runner` | Critical user flows and smoke checks on the candidate |
| `performance-reviewer` | Required benchmarks/latency/size budgets vs baseline |
| `doc-reviewer` | README/manual/protocol/CHANGELOG/mirrors and migration notes |

## Workflow

1. Confirm candidate revision, versioning policy and required gates.
2. Collect fresh evidence for each gate (commands, artifacts, environment).
3. Identify blockers (must fix) vs follow-ups (accepted with owner).
4. Verify rollback/upgrade/migration instructions and generated artifacts.
5. Report GO / NO-GO with evidence and residual risk; team does not publish without explicit authorization.

## Exit Criteria

- [ ] All required CI/check commands executed fresh and recorded
- [ ] No unaccepted CRITICAL/HIGH security or correctness blockers
- [ ] Changelog/docs/mirrors/migration/rollback complete
- [ ] Artifact/package smoke verification recorded (if applicable)

## Deliverables and handoff

Deliverables: GO/NO-GO verdict; gate checklist with commands/artifacts; blockers vs accepted follow-ups; rollback/migration and monitoring readiness.

Handoff: lead-mediated: release-reviewer requests evidence from each lens and produces one GO/NO-GO verdict.

## When not to use

Pre-implementation design, routine per-change review or release work with no candidate revision.
