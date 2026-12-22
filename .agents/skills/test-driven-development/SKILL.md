---
name: test-driven-development
description: "Use before writing or changing behavior in any feature, bug fix or refactor. Enforces red-green through pre-agreed seams, vertical slices, good-test criteria and anti-pattern checks (tautological, implementation-coupled, mock drift)."
---

# Test-Driven Development (TDD)

**Iron law:** no production code without a failing test first. If you wrote implementation before the test, delete it and start from the test.

## Pre-Agreed Seams

Tests live at **seams**: public interfaces where behavior is observed without reaching inside. Before writing tests, write down the seams under test and confirm them with the user. No test at an unconfirmed seam. Give each proposed seam a one-line note on what it catches and what it misses; prefer existing/highest seams and the fewest seams that cover the critical paths. If the interface shape itself is in question, use `codebase-design` vocabulary and settle the interface first.

## Red-Green-Refactor

1. **RED**: write the smallest focused test describing the desired behavior or bug at an agreed seam. Run it and verify it fails for the expected reason (not a syntax/import mistake).
2. **GREEN**: write the minimum production code to make the test pass. Do not anticipate future tests or add speculative abstraction.
3. **REFACTOR**: clean duplication/naming while green and rerun focused + relevant tests. Keep refactors small and behavior-preserving; larger design refactors belong to review/cleanup (`code-review`/`code-simplification`), not red-green scope creep.

Work in **vertical slices**: one test -> one implementation -> repeat, each tracer-bullet responding to what the last cycle taught you. Do not write all tests first and all implementation later (horizontal slicing creates brittle tests for imagined behavior).

## What a Good Test Looks Like

- Tests observable behavior through public interfaces, reads like a specification, survives internal refactors; describes WHAT not HOW.
- One logical assertion/behavior per test; descriptive names; Arrange-Act-Assert; deterministic fixtures/temp resources; no sleeps/network unless explicitly integration-scoped.
- Expected values come from an **independent source of truth** (known-good literal, worked example, spec, recorded response), never recomputed the way the code computes them.
- Covers error paths, boundaries and regressions. A bug fix's test must reproduce the original failure.
- **Mock only at system boundaries** (external APIs, sometimes database/FS, time/randomness), never your own internal classes; prefer dependency injection and specific SDK-style interfaces.

## Anti-Patterns to Reject

- **Implementation-coupled**: mocks internal collaborators, tests private methods, or verifies side channels (e.g. querying DB instead of the interface). Tell: breaks on refactor with unchanged behavior.
- **Tautological**: assertion recomputes expected value the way code does, so it can never disagree.
- **Mock drift**: mock returns/raises something the real dependency never would; take mock behavior from docs/types/recorded response/contract test.
- **Horizontal slicing**: bulk-writing tests for imagined behavior before implementation; commit to structure before understanding.

## Exceptions

Ask the owner before skipping TDD for throwaway prototypes (`prototype`), generated code or pure configuration/docs edits. "I'll add tests later" is not a valid exception for behavior changes.

## Completion

- Run the focused test while iterating and the broader relevant suite before claiming completion.
- Report actual test output and failures honestly; do not weaken assertions or skip tests to make a change pass.
- Use `test-harness` for test skeletons/coverage workflows and `verification-before-completion` before reporting done.
