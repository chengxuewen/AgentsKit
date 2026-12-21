---
name: writing-plans
description: "Use when an approved design or requirement needs a concrete multi-step implementation plan before touching code. Produces bite-sized, verifiable tasks with exact files, test-first steps, commands and risks."
---

# Writing Plans

Create an implementation plan that a fresh engineer (or agent) with limited context can execute safely.

## Inputs

An approved design/spec or a clear requirement; relevant repository conventions, memory decisions/pitfalls and existing tests.

## Plan Document

Default location: `docs/plans/YYYY-MM-DD-<topic>.md` unless the project specifies another path. Include:

```markdown
# <Feature> Implementation Plan

Goal: <one sentence>
Architecture: <2-3 sentences>
Tech stack / constraints: <...>
Assumptions and open questions: <...>

## Task 1: <component>
Files: create/modify `path:line`, test `path`
1. Write failing test: <what it asserts>
2. Run: `<focused test command>` (expect failure)
3. Implement: <minimal behavior>
4. Run: `<focused test command>` (expect pass)
5. Verify: `<typecheck/lint/related tests>`
6. Commit: `<suggested message>`
```

## Rules

- Each step is one small action (roughly 2-5 minutes or one logical edit).
- Every task names exact file paths and verification commands; avoid vague steps like "implement feature".
- Sequence tests before implementation (TDD), keep riskiest/unknown integration first when it drives the design.
- Include error handling, backward compatibility, migration/rollback and documentation updates where relevant.
- Keep each task independently verifiable and commit-sized; order tasks so the workspace stays green.
- Identify risks, unknowns and decisions that require owner confirmation; do not hide assumptions.

## After Writing

Review the plan for missing dependencies and scope creep. Present it for approval when required by project rules. If implementation is approved, hand off to `executing-plans` or `subagent-driven-development`.
