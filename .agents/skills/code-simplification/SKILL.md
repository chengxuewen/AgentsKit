---
name: code-simplification
description: "Use when code is hard to understand, files/functions exceed size thresholds, duplication or dead code is suspected, or before refactoring. Applies Chesterton's Fence, behavior-preserving verification and deep-module deepening/deletion-test surveys without removing justified safeguards."
---

# Code Simplification

Only remove or reshape complexity you understand. Behavior preservation comes first.

## Chesterton's Fence

Before removing/changing unfamiliar code, trace why it exists: `git blame`/`git log`, comments, issues, decisions/pitfalls memory, ADRs. If a reason exists, keep it or replace it with an equivalent, documented solution.

## Smell Thresholds (guidelines, not dogma)

- File >500-800 lines, function >50 lines, nesting >4 levels, >5 parameters, >10 match/switch arms or high cyclomatic complexity.
- Duplicated logic, dead code, unused exports/imports, unnecessary abstraction layers, speculative configuration.
- Use the project's linters/metrics (`ruff`, `eslint`, `clippy`, `golangci-lint`, etc.) as evidence.

## Process

0. Scope to recently changed code and keep names/behavior meaningful; a simplification should make a new team member understand it faster than the original.
1. Establish a behavior baseline: relevant tests/type checks pass before changes.
2. Identify a concrete target and its reason. Prefer "make the change easy, then make the easy change": prefactor when it makes the real change simpler.
3. Refactor in small slices: extract helpers, flatten early returns, remove dead code after reference search, collapse needless wrappers.
4. Keep public contracts/backward compatibility unless an explicit breaking change is approved.
5. Rerun tests and diff review; record intentional "fence" comments for non-obvious complexity that must remain.

## Architecture Deepening Survey

Use `codebase-design` vocabulary (**module**, **interface**, **depth**, **seam**, **adapter**, **leverage**, **locality**):

- **Scope before scanning (YAGNI)**: follow the user's named area or recent git hot spots; read `GLOSSARY.md` and relevant ADRs first.
- Look for shallow modules (interface nearly as complex as implementation), concepts requiring bouncing across many small modules, pure helpers extracted only for testability while real bugs hide in callers, leaked seams and untested/hard-to-test modules.
- Apply the **deletion test** to shallow suspects: deleting it should either vanish complexity (pass-through) or concentrate complexity (valuable). Classify dependencies (in-process, local-substitutable, remote-owned port/adapter, true external mock).
- Present candidates with module/files, problem, proposed change, benefits in locality/leverage/testing, before/after sketch and recommendation strength (`Strong`/`Worth exploring`/`Speculative`), plus a top recommendation. Do not propose detailed interfaces until the human picks one; then use `codebase-design` design-it-twice and `brainstorming`.
- Do not re-litigate ADRs; surface a conflict only when real friction warrants reopening, marked clearly. A `repo-audit` can help gather hot spots; no code changes without confirmation.
- Replace, don't layer tests: delete obsolete shallow-module tests and add behavior tests at the deepened interface.

## Anti-Patterns

Deleting code you do not understand, over-abstracting small differences, changing public APIs silently, padding implementation to look deep, introducing a one-adapter hypothetical seam, or "simplifying" performance-critical paths without profiling evidence.
