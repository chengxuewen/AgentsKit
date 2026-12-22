---
name: subagent-driven-development
description: "Use when an approved plan has mostly independent tasks and you want fast in-session execution with fresh context per task. Dispatches one implementer per task followed by spec-compliance review and code-quality review."
---

# Subagent-Driven Development

Use fresh subagents per task with two-stage review to keep quality high and context clean.

## When to Use

- An approved plan exists with tasks that are mostly independent (or a task graph with blockers/frontier).
- Work stays in the current session and benefits from isolated context per task.
- For a single sequential execution with human checkpoints, prefer `executing-plans`.

## Process

For each ready task (frontier item whose blockers are done):

1. **Implementer**: dispatch a **fresh context window** subagent with the task/spec reference, constraints, acceptance criteria and verification commands. Communicate via context pointers (paths/commits/research notes) instead of duplicating context. The implementer works in its isolated workspace, calls `test-driven-development`/`incremental-implementation`, tests, self-reviews and reports changes + command output.
2. **Spec review**: dispatch a fresh read-only reviewer to compare the diff against the task requirements/spec and acceptance criteria. Fix gaps before continuing.
3. **Code-quality review**: dispatch a fresh read-only reviewer to check correctness, security, maintainability, tests and project rules (two-axis `requesting-code-review` when a spec exists). Fix important issues and rerun verification.
4. **Integrate and unblock**: merge the completed task into the integration branch (or approved target), rerun affected checks, then release newly unblocked frontier tasks. Clean up temporary worktrees/branches after integration.
5. **Mark complete** only after both reviews pass and fresh tests/checks succeed. Update the plan/task list.

After all tasks: run the full relevant suite and a final whole-branch review (Standards + Spec), then summarize evidence.

## Rules

- Give each task to one writer at a time unless files/workspaces are strictly disjoint.
- Start every subagent fresh; do not fork polluted parent context, and keep subagent communication sparse.
- Do not accept "done" reports without inspecting the diff and test output.
- Preserve reviewer independence: reviewers must be read-only and see requirements, not just the proposed solution.
- If an implementer is blocked or confused, answer questions with context pointers instead of guessing.
- Keep reviewer feedback in `requesting-code-review` severity terms; fix CRITICAL/HIGH before moving on.
- Do not commit/push/merge beyond the project's authorization; in AgentsKit repo rules, owner approval is required unless explicitly granted.
