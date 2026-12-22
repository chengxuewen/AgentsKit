---
name: writing-plans
description: "Use when an approved design or requirement needs a concrete multi-step implementation plan before touching code. Produces bite-sized, verifiable tracer-bullet slices with blocking edges, test-first steps, commands and risks."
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
Blocked by: <task numbers or None>
Files: create/modify `path:line`, test `path`
1. Write failing test: <what it asserts>
2. Run: `<focused test command>` (expect failure)
3. Implement: <minimal behavior>
4. Run: `<focused test command>` (expect pass)
5. Verify: `<typecheck/lint/related tests>`
6. Commit: `<suggested message when commits are authorized>`
```

## Rules

- Each step is one small action (roughly 2-5 minutes or one logical edit).
- Every task names exact file paths and verification commands; avoid vague steps like "implement feature".
- Sequence tests before implementation (TDD), keep riskiest/unknown integration first when it drives the design.
- Include error handling, backward compatibility, migration/rollback and documentation updates where relevant.
- Keep each task independently verifiable and commit-sized; order tasks so the workspace stays green.
- Identify risks, unknowns and decisions that require owner confirmation; do not hide assumptions.

## Tracer-Bullet Tickets and Task Graphs

When splitting a plan/spec into executable tickets (locally or on an issue tracker):

- Each slice cuts a narrow but complete path through every layer (schema/API/UI/tests), is demoable or verifiable on its own, and fits in one fresh context window.
- Prefactor first when it makes implementation easier ("make the change easy, then make the easy change").
- Declare each ticket's **blocking edges** (tickets that must complete first). Work the **frontier**: any ticket whose blockers are done. Keep blocking edges honest; merge or split tickets until the user approves the granularity.
- Describe deliverable behavior and acceptance criteria durably; avoid brittle file paths/line numbers in tickets that may be executed later.
- **Wide mechanical refactors** (rename/retype a shared symbol touching many call sites) do not fit one vertical slice: sequence them as **expand -> migrate batches -> contract** (add new form beside old, migrate per package/directory keeping green, then delete old form) with blocking edges; use an integration branch if batches cannot stay green alone.
- For large multi-period efforts, work in **fidelity passes** (sketch end-to-end thin flows -> real structure/models/failure paths -> hardening/detail); each pass ends usable with a ranked known-issues list. Never defer security or money/data correctness; re-plan after stepping back if a pass doubles expected effort.
- When estimating, separate AI-speed work (drafts, coding, iteration, plus review/fix time) from human/external bottlenecks (decisions, taste, access, approvals, waiting); give a range, name the dominant part and state uncertainty instead of human-only defaults.
- Keep a short plan/ticket format concise; do not turn planning into implementation.

## After Writing

Review the plan for missing dependencies and scope creep. Present it for approval when required by project rules. If implementation is approved, hand off to `executing-plans` or `subagent-driven-development`.
