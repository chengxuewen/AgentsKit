---
name: incremental-implementation
description: "Use for multi-file or multi-layer changes such as a type/protocol flowing from core to backend to UI, dependency/build changes or risky refactors. Delivers thin vertical tracer-bullet slices where each slice is implemented, verified immediately and tested before the next."
---

# Incremental Implementation

Build one thin vertical slice at a time so every checkpoint is compilable, tested and bisectable.

## Slice Cycle

Pick the smallest end-to-end slice from the task list -> implement -> verify immediately -> test -> inspect diff and update task status -> commit/checkpoint when authorized -> next slice.

Do not stack a second slice on top of an unverified change. If a slice fails, stop, reproduce and isolate the failure with `systematic-debugging`; fix or revert before continuing.

## Risk-First Slicing

Prove the riskiest/unknowable link first (new transport, external integration, migration path), then build around it. For example: add shared type -> handle it in backend -> wire frontend -> end-to-end test.

## Rules

- State which layer/feature variant each slice touches; keep layer boundaries explicit. A vertical tracer-bullet slice cuts every needed layer but stays narrow.
- Keep each slice sized for one fresh context window; prefactor first when it makes the feature easier.
- Keep the workspace check green after every slice; if it breaks another module, the slice is too wide.
- Verify with the cheapest meaningful command for the slice immediately (type check + module tests), then the full relevant suite for cross-cutting changes.
- Keep slices small (roughly <=150 lines, <=5 files, <=2 layers); larger work should split.
- Use feature flags for risky rollouts and verify each relevant variant.
- **Wide mechanical refactors** follow expand-contract instead of one vertical slice: add the new form beside the old, migrate call sites in green batches (per package/directory), then delete the old form; track blockers/frontier with `writing-plans`.
- Commit atomically with conventional messages only when the project/owner authorizes commits; do not mix unrelated refactors.
- Report the verification command and observed result for each slice; never rely on a previous slice's test run.

## Checklist Per Slice

- [ ] Slice traces to a requirement/task and states its touched layer/files
- [ ] Changed module type-checks/compiles
- [ ] Focused tests pass (new/updated + nearby) immediately after the change
- [ ] Lint/format clean on changed files
- [ ] UI changes verified in runtime/browser when applicable
- [ ] Cross-layer change has integration/contract test
- [ ] Whole-workspace check remains green
- [ ] Failure/blocker and next step recorded before continuing
