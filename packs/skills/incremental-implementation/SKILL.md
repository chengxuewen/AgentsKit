---
name: incremental-implementation
description: "Use for multi-file or multi-layer changes such as a type/protocol flowing from core to backend to UI, dependency/build changes or risky refactors. Delivers thin vertical slices where each slice is implemented, verified, tested and committed before the next."
---

# Incremental Implementation

Build one thin vertical slice at a time so every checkpoint is compilable, tested and bisectable.

## Slice Cycle

Implement -> verify -> test -> commit -> next slice.

## Risk-First Slicing

Prove the riskiest/unknowable link first (new transport, external integration, migration path), then build around it. For example: add shared type -> handle it in backend -> wire frontend -> end-to-end test.

## Rules

- State which layer/feature variant each slice touches; keep layer boundaries explicit.
- Keep the workspace check green after every slice; if it breaks another module, the slice is too wide.
- Verify with the cheapest meaningful command for the slice (type check + module tests), then full relevant suite for cross-cutting changes.
- Keep slices small (roughly <=150 lines, <=5 files, <=2 layers); larger work should split.
- Use feature flags for risky rollouts and verify each relevant variant.
- Commit atomically with conventional messages; do not mix unrelated refactors.

## Checklist Per Slice

- [ ] Changed module type-checks/compiles
- [ ] Focused tests pass (new/updated + nearby)
- [ ] Lint/format clean on changed files
- [ ] UI changes verified in runtime/browser when applicable
- [ ] Cross-layer change has integration/contract test
- [ ] Whole-workspace check remains green
