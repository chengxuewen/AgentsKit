---
name: docs-governance-team
description: "Audits and improves repository documentation, decisions, memory and the agent governance tree for consistency and accuracy. Use before phase transitions or when docs/memory drift is suspected."
mode: primary
lead: doc-reviewer
members: [architect, researcher, doc-updater, code-reviewer]
skills: [doc-audit, repo-audit, lesson-review, ecosystem-scan, writing-skills, verification-before-completion]
model: inherit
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
