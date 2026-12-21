---
name: incident-postmortem-team
description: "Investigates a production incident, repeated failure or bad agent session, reconstructs evidence, finds root causes and records preventive actions. Use for blameless postmortems and reliability follow-up."
mode: primary
lead: tech-lead
members: [researcher, sre-reviewer, build-error-resolver, code-reviewer, security-reviewer, e2e-runner, doc-updater]
skills: [systematic-debugging, observability-and-instrumentation, session-diagnosis, think-before-act, verification-before-completion, lesson-review, handoff]
when_not_to_use: "Simple isolated bug fixes with clear root cause and no incident/reliability/process lessons; do not use for blame or punitive reviews."
max_rounds: 3
stop_conditions: [timeline/evidence unavailable or contradictory, sensitive data/secrets would be exposed, production access would be changed, preventive action needs owner decision]
handoff: "lead-mediated: tech-lead reconsiders evidence with independent lenses; doc-updater records agreed actions and owners."
deliverables: [incident timeline and impact, root causes with evidence, preventive actions with owner and verification, runbook/alert/docs/memory updates, open questions and residual risk]
model: inherit
---

# Incident and Postmortem Team

## Purpose

Run a blameless, evidence-based investigation of production incidents, repeated failures or failed agent sessions and turn findings into preventive actions.

## Roster

| Role | Responsibility |
|---|---|
| `tech-lead` | Coordinates timeline, interviews/evidence and final review |
| `researcher` | Collects logs, commits, metrics and external evidence (read-only) |
| `sre-reviewer` | Reliability, observability, capacity and rollback/alert analysis |
| `build-error-resolver` | Reproduces/fixes build or tooling failures minimally |
| `code-reviewer` | Reviews contributing code/design causes and fixes |
| `security-reviewer` | Checks security/privacy implications and data exposure |
| `e2e-runner` | Verifies repaired critical flows in real runtime |
| `doc-updater` | Writes postmortem, runbook/docs/memory updates |

## Workflow

1. Define incident scope/impact/timeline boundaries and safe evidence collection constraints.
2. Reconstruct facts (what/when/impact) separately from hypotheses; preserve logs/metrics links.
3. Identify contributing causes (technical, process, observability, agent-instruction) and what went well.
4. Agree preventive actions with owner, due date and verification method; apply code/docs/memory fixes as authorized.
5. Verify fixes/regression checks and publish a concise postmortem summary; track follow-ups in backlog.

## Deliverables and handoff

Deliverables: incident timeline and impact; root causes with evidence; preventive actions with owner and verification; runbook/alert/docs/memory updates; open questions and residual risk.

Handoff: lead-mediated; tech-lead coordinates independent lenses and records agreed actions.

## Stop conditions

Stop if timeline/evidence is unavailable or contradictory, sensitive data/secrets would be exposed, production access would be changed or a preventive action needs owner decision.

## When not to use

Simple isolated bug fixes with clear root cause and no incident/reliability/process lessons; do not use for blame or punitive reviews.
