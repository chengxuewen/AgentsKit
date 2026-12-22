---
name: code-simplification
description: "Use when code is hard to understand, files/functions exceed size thresholds, duplication or dead code is suspected, or before refactoring. Applies Chesterton's Fence and behavior-preserving verification to reduce complexity without removing justified safeguards."
---

# Code Simplification

Only remove or reshape complexity you understand. Behavior preservation comes first.

## Chesterton's Fence

Before removing/changing unfamiliar code, trace why it exists: `git blame`/`git log`, comments, issues, decisions/pitfalls memory. If a reason exists, keep it or replace it with an equivalent, documented solution.

## Smell Thresholds (guidelines, not dogma)

- File >500-800 lines, function >50 lines, nesting >4 levels, >5 parameters, >10 match/switch arms or high cyclomatic complexity.
- Duplicated logic, dead code, unused exports/imports, unnecessary abstraction layers, speculative configuration.
- Use the project's linters/metrics (`clippy`, `ruff`, `eslint`, `golangci-lint`, etc.) as evidence.

## Process

1. Establish a behavior baseline: relevant tests/type checks pass before changes.
2. Identify a concrete simplification target and its reason.
3. Refactor in small slices: extract helpers, flatten early returns, remove dead code after reference search, collapse needless wrappers.
4. Keep public contracts/backward compatibility unless an explicit breaking change is approved.
5. Rerun tests and diff review; record intentional "fence" comments for non-obvious complexity that must remain.

## Anti-Patterns

Deleting code you do not understand, over-abstracting small differences, changing public APIs silently, or "simplifying" performance-critical paths without profiling evidence.
