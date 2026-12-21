---
name: subagent-driven-development
description: "Use when an approved plan has mostly independent tasks and you want fast in-session execution with fresh context per task. Dispatches one implementer per task followed by spec-compliance review and code-quality review."
---

# Subagent-Driven Development

Use fresh subagents per task with two-stage review to keep quality high and context clean.

## When to Use

- An approved plan exists with tasks that are mostly independent.
- Work stays in the current session and benefits from isolated context per task.
- For a single parallel-session execution with human checkpoints, prefer `executing-plans`.

## Process

For each task in order:

1. **Implementer**: dispatch a fresh subagent with the full task text, relevant file paths, constraints, acceptance criteria and required verification commands. The implementer works, tests, self-reviews and reports changes + command output.
2. **Spec review**: dispatch a reviewer to compare the diff against the task requirements and acceptance criteria. Fix any gaps before continuing.
3. **Code-quality review**: dispatch a reviewer to check correctness, security, maintainability, tests and project rules. Fix important issues and rerun verification.
4. **Mark complete** only after both reviews pass and fresh tests/checks succeed. Update the plan/task list.

After all tasks: run the full relevant suite and a final whole-branch review, then summarize evidence.

## Rules

- Give each task to one writer at a time unless files are strictly disjoint.
- Do not accept "done" reports without inspecting the diff and test output.
- Preserve reviewer independence: reviewers must be read-only and see requirements, not just the proposed solution.
- If an implementer is blocked or confused, answer questions with context instead of guessing.
- Keep reviewer feedback in `requesting-code-review` severity terms; fix CRITICAL/HIGH before moving on.
