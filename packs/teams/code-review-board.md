---
name: code-review-board
description: "Runs a multi-perspective read-only review of a diff or feature for correctness, security, performance, documentation and maintainability. Use before merge or after a major implementation."
mode: primary
lead: review-lead
members: [architect, code-reviewer, security-reviewer, performance-reviewer, doc-reviewer]
skills: [requesting-code-review, receiving-code-review, code-simplification, security-hardening, performance-optimization, verification-before-completion, doc-audit, doubt-driven-development, accessibility-engineering]
model: inherit
when_not_to_use: "Small single-lens diffs or trivial changes; do not use the board as a rubber stamp."
max_rounds: 2
stop_conditions: [missing base/head revisions or requirements, findings cannot be verified with evidence, unresolved CRITICAL/HIGH blockers, scope creep beyond the diff]
handoff: "lead-mediated: review-lead consolidates independent findings and routes fixes back to authors; reviewers are read-only."
deliverables: [PASS/BLOCK verdict, deduplicated findings by severity with evidence, verification evidence reviewed, residual risk and re-review items]
---

# Code Review Board

## Purpose

Produce a consolidated, evidence-based review verdict from independent perspectives.

## Roster

| Role | Lens |
|---|---|
| `review-lead` | Scope, assignment, deduplication, pass/block verdict (read-only) |
| `architect` | Requirements fit, design boundaries, compatibility, migration risk |
| `code-reviewer` | Correctness, maintainability, tests and regressions |
| `security-reviewer` | Trust boundaries, authz, injection, secrets, dependencies |
| `performance-reviewer` | Complexity, allocations, I/O, UI/runtime performance evidence |
| `doc-reviewer` | Docs/ADRs/mirrors/placeholders consistency |

Language reviewers (`python-reviewer`, `rust-reviewer`, etc.) may be added for deep stack-specific review.

## Workflow

1. review-lead prepares base/head SHAs, changed files, requirement summary and verification evidence.
2. Members review independently (read-only) and report findings with severity, file:line, impact and fix.
3. review-lead consolidates duplicate/conflicting findings and asks authors to verify disputed claims.
4. Pass only if no CRITICAL/HIGH issues remain; otherwise list blockers and re-review after fixes.

## Output

Verdict (PASS / BLOCK), findings by severity, verified evidence, open questions and residual risk. The board never edits code, commits or pushes.

## Deliverables and handoff

Deliverables: PASS/BLOCK verdict; deduplicated findings by severity with evidence; verification evidence reviewed; residual risk and re-review items.

Handoff: lead-mediated: review-lead consolidates independent findings and routes fixes back to authors; reviewers are read-only.

## When not to use

Small single-lens diffs or trivial changes; do not use the board as a rubber stamp.
