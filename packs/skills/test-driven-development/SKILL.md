---
name: test-driven-development
description: "Use before writing or changing behavior in any feature, bug fix or refactor. Enforces red-green-refactor: write a failing test, watch it fail, write the minimum code to pass, then refactor."
---

# Test-Driven Development (TDD)

**Iron law:** no production code without a failing test first. If you wrote implementation before the test, delete it and start from the test.

## Red-Green-Refactor

1. **RED**: write the smallest focused test describing the desired behavior or bug. Run it and verify it fails for the expected reason (not a syntax/import mistake).
2. **GREEN**: write the minimum production code to make the test pass. Do not add unrelated behavior or speculative abstraction.
3. **REFACTOR**: clean duplication and naming while all tests stay green; rerun the focused test and the relevant suite.

## Good Tests

- Test behavior/contracts and observable outcomes, not private implementation details.
- One logical assertion/behavior per test; descriptive names explaining the scenario.
- Use Arrange-Act-Assert; deterministic fixtures and temporary resources; no sleeps/network unless explicitly integration-scoped.
- Cover error paths, boundaries and regressions. A bug fix's test must reproduce the original failure.

## Exceptions

Ask the owner before skipping TDD for throwaway prototypes, generated code or pure configuration/docs edits. "I'll add tests later" is not a valid exception for behavior changes.

## Completion

- Run the focused test while iterating and the broader relevant suite before claiming completion.
- Report actual test output and failures honestly; do not weaken assertions or skip tests to make a change pass.
- Use `test-harness` for test skeletons/coverage workflows and `verification-before-completion` before reporting done.
