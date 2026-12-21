# Testing (common)

## Default Standard

- Target **80%+ meaningful coverage** unless the project documents a justified different threshold.
- Test behavior and contracts, not implementation details. Every bug fix gets a regression test that fails before the fix.
- Required layers where applicable: unit, integration/contract and end-to-end for critical user flows.

## Test-Driven Development

1. **RED**: write the smallest test that expresses the requirement; run it and watch it fail for the expected reason.
2. **GREEN**: write the minimal implementation that passes; do not add speculative behavior.
3. **REFACTOR**: clean up while keeping tests green; rerun the relevant suite.

## Test Design

- Use Arrange-Act-Assert structure and descriptive behavior names.
- Keep tests isolated, deterministic and runnable offline; avoid sleeps, network and shared mutable state. Use fakes/fixtures/temp dirs and condition-based waiting.
- Prefer few high-value tests over redundant mocks; mock at external boundaries, not internal implementation.
- Cover happy paths, validation errors, failure modes, boundaries and regression cases.

## Failure Handling

- Read the complete failure output first; do not guess.
- Verify the test itself is correct before changing production code, but never weaken assertions to hide a bug.
- Reproduce consistently, fix root cause, rerun the focused test then the full suite.
- On environment/platform failure, record the exact command and platform; do not claim it passed elsewhere.

## Verification Commands

Run the project's documented commands (e.g. `pytest`, `cargo test`, `npm test`, `go test ./...`, `ctest`) and report actual output. For flaky tests, quarantine with an owner and ticket rather than retrying silently.
