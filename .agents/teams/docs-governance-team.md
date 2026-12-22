---
name: docs-governance-team
description: "Audits and improves repository documentation, decisions, memory and the agent governance tree for consistency and accuracy. Use before phase transitions or when docs/memory drift is suspected."
mode: primary
lead: doc-reviewer
members: [architect, researcher, doc-updater, code-reviewer]
skills: [doc-audit, repo-audit, lesson-review, ecosystem-scan, writing-skills, verification-before-completion, documentation-and-adrs, research, session-diagnosis]
model: inherit
when_not_to_use: "Tiny typo fixes or docs-only edits with no cross-document/decision consistency risk."
max_rounds: 2
stop_conditions: [ownership/decision conflicts require owner ruling, behavior cannot be verified against code, unbounded docs scope, missing source of truth]
handoff: "lead-mediated: doc-reviewer confirms findings; doc-updater applies approved updates; code-reviewer verifies code claims."
deliverables: [audit findings with evidence, confirmed docs/ADR/memory updates, link/check verification, remaining open questions]
---

# Docs and Governance Team

## Purpose

Keep documentation, memory, rules, skills and roles truthful and consistent with the repository.

## Roster

| Role | Responsibility |
|---|---|
| `doc-reviewer` (lead) | Audit scope, dimensions, findings consolidation (read-only) |
| `architect` | Checks architecture/contracts/decision consistency |
| `researcher` | Verifies claims/links/sources and external docs references |
| `doc-updater` | Applies confirmed updates to docs/ADRs/memory/mirrors |
| `code-reviewer` | Verifies code examples/claims and that docs match implementation |

## Workflow

1. Inventory docs, memory, `.agents/` tree and run read-only checks (links, status/check, tests if safe).
2. Audit decisions liveness, cross-doc contradictions, agent-system validity, gaps and status accuracy.
3. Present findings with severity/evidence; confirm fixes with owner unless already authorized.
4. Apply updates via doc-updater, keeping English + zh-CN mirrors and relative links valid.
5. Re-run checks and report what changed/what remains.

## Exit Criteria

- [ ] Findings deduplicated with file:line evidence
- [ ] Confirmed fixes applied; links/tests checks pass
- [ ] Memory/status/ADR indexes updated
- [ ] Remaining open questions/placeholders labeled honestly

## Deliverables and handoff

Deliverables: audit findings with evidence; confirmed docs/ADR/memory updates; link/check verification; remaining open questions.

Handoff: lead-mediated: doc-reviewer confirms findings; doc-updater applies approved updates; code-reviewer verifies code claims.

## When not to use

Tiny typo fixes or docs-only edits with no cross-document/decision consistency risk.
