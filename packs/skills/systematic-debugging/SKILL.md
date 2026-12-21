---
name: systematic-debugging
description: "Use when encountering any bug, test failure, crash, unexpected behavior or performance regression before proposing fixes. Follows four phases to find the root cause before changing code."
---

# Systematic Debugging

**Iron law:** no fix without root-cause investigation first. Random patches hide symptoms and create new bugs.

## Phase 1: Reproduce and Read Evidence

- Read the complete error/stack trace, logs, inputs and recent diff; note exact file:line/error codes.
- Reproduce consistently with the smallest command/fixture. Record platform, environment and versions.
- Check `.agents/memorys/pitfalls.md` and recent changes for similar issues.

## Phase 2: Trace and Narrow

- Trace the data/control flow from symptom to source; inspect inputs, state transitions and boundaries.
- Add temporary logging/breakpoints/assertions if needed (remove afterward).
- Use bisect/git blame/tests to isolate when the behavior changed.
- Distinguish observed facts from assumptions; list competing hypotheses.

## Phase 3: Hypothesis and Minimal Test

- Choose the strongest hypothesis and predict the evidence it implies.
- Test one variable at a time; change only what is necessary to confirm/refute the hypothesis.
- If a fix fails, stop and re-read evidence; do not stack another guess.
- For timing/async bugs use condition-based waiting/timeouts rather than arbitrary sleeps; for races reproduce under stress and inspect synchronization.

## Phase 4: Fix, Verify and Prevent

- Fix the root cause at the right layer; add defense in depth where boundaries justify it.
- Add a regression test that fails before and passes after; run focused then full relevant tests.
- Verify the original symptom is gone in the real runtime (not only unit code).
- Record the lesson in `.agents/memorys/pitfalls.md` (`lesson-review`) and add a guard/rule if recurring.
