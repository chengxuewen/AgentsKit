---
name: requesting-code-review
description: "Use after completing a task, feature or bug fix, and before merging or completing a branch. Prepares a focused review brief with requirements, base/head revisions, changed files and verification evidence for an independent reviewer."
---

# Requesting Code Review

Review early and between tasks so issues do not cascade.

## When

- After each plan task in subagent-driven development
- After any major feature/fix or before merging
- Before refactoring (baseline review) or when stuck

## Prepare the Brief

1. Identify base and head revisions (for example `git rev-parse HEAD~1` and `git rev-parse HEAD`, or the merge-base with the target branch).
2. Summarize what changed, the requirement/plan it should satisfy, key design decisions and known risks.
3. List changed files and exact verification commands run with results.
4. Dispatch an independent read-only reviewer (`code-reviewer` or specialist reviewers) with the brief. Do not ask for a rubber stamp; ask for correctness, security, regression and test risks.

## Handle Feedback

- Fix CRITICAL issues immediately; fix HIGH issues before proceeding.
- For MEDIUM/LOW, fix or record a follow-up with rationale.
- Push back with technical reasoning if a finding is wrong; verify against the code first.
- Rerun affected checks after fixes and confirm the reviewer's specific scenario is covered.

## Output Format

Findings should include severity, file:line, problem, impact, evidence and suggested fix. Summarize pass/block status and residual risks.
