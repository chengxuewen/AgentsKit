---
name: systematic-debugging
description: "Use when encountering any bug, test failure, crash, unexpected behavior or performance regression before proposing fixes. Follows a disciplined diagnosis loop: build a tight red-capable feedback loop, reproduce/minimise, rank falsifiable hypotheses, instrument one variable at a time, fix with a regression test and clean up evidence."
---

# Systematic Debugging

**Iron law:** no fix without a tight red-capable feedback loop and root-cause investigation. Random patches hide symptoms and create new bugs.

## Redact First

Redact secrets in commands, outputs and captured artifacts (`<REDACTED>`); use env vars for credentials rather than echoing them. Quote only lines carrying signal. If redacted evidence is insufficient, say so and ask for access or a captured artifact.

## Phase 1: Build a Tight Feedback Loop

Spend disproportionate effort here. If you have a pass/fail signal that goes **red on this exact bug**, bisection, hypothesis testing and instrumentation all consume it. If you do not have one, stop reading code and build one.

Candidate loops in rough preference order: failing test at a seam that reaches the bug; HTTP/curl script against dev server; CLI invocation with fixture diffing output; headless browser script asserting DOM/console/network; replay a captured trace/payload; throwaway harness exercising the bug path; property/fuzz loop; bisection harness; differential old-vs-new loop; last-resort HITL script with the user. Use fresh-context subagents only for isolated fact-finding if useful.

**Tighten the loop:** faster (cache setup, narrow scope), sharper (assert exact symptom, not just "no crash"), deterministic (pin time/RNG, isolate filesystem, freeze network). For non-deterministic bugs raise reproduction rate (loop 100x, parallelise, stress, narrow timing) until debuggable.

**Completion gate — Phase 1 is done only when you can name one command you already ran at least once (show invocation + redacted output) that is:**
- [ ] **Red-capable**: drives the actual bug code path and asserts the user's exact symptom, so it fails on this bug and passes once fixed.
- [ ] **Deterministic**: same verdict each run (or high, pinned reproduction rate for flakes).
- [ ] **Fast**: seconds, not minutes.
- [ ] **Agent-runnable**: unattended; human input only through a structured loop if truly unavoidable.

**No red-capable command, no Phase 2.** If you genuinely cannot build a loop, stop and list what you tried; ask for (a) access to a reproducing environment, (b) a redacted artifact (HAR/log/core/screen recording with timestamps) or (c) permission for temporary instrumentation. Do not proceed to hypothesise without a loop.

## Phase 2: Reproduce and Minimise

Run the loop and confirm it fails with the **user's** failure mode (not a nearby different bug). Capture the exact symptom/output/timing. Then shrink the scenario one input/caller/config/data/step at a time, rerunning after each cut, keeping only what is load-bearing. Done when removing any remaining element makes the loop green. The minimised repro becomes the regression test.

## Phase 3: Hypothesise

Generate **3-5 ranked falsifiable hypotheses** before testing any. Each must state a prediction:

> "If `<X>` is the cause, then `<changing Y>` will make the bug disappear / `<changing Z>` will make it worse."

Show the ranked list to the user before testing (cheap checkpoint; they often re-rank instantly from domain knowledge); proceed if AFK. Discard vibes without predictions.

## Phase 4: Instrument and Isolate

Change **one variable at a time**; each probe maps to a Phase 3 prediction. Prefer debugger/REPL breakpoint over logs; use targeted logs at boundaries that distinguish hypotheses; never "log everything and grep". Tag temporary logs with a unique prefix (`[DEBUG-a4f2]`) so cleanup is one grep.

For performance regressions: establish baseline measurement/benchmark/profiler/query plan first, then bisect; measure first, fix second. For timing/async bugs use condition-based waiting/timeouts rather than arbitrary sleeps; inspect synchronization under stress.

## Phase 5: Fix and Regression Test

Write the regression test **before the fix** only at a **correct seam** — one that exercises the real bug pattern as it occurs at the call site. If the only seam is too shallow for the chain that triggered the bug, a test there gives false confidence; **no correct seam is itself a finding** (flag it for `codebase-design`/architecture work).

If a correct seam exists: turn the minimised repro into a failing test at that seam; watch it fail (if forced by mutation/fixture, diff against pristine copy to prove the mutation landed); apply the root-cause fix at the right layer; watch it pass; rerun the Phase 1 loop against the original un-minimised scenario.

## Phase 6: Cleanup and Prevent

- [ ] Original repro no longer reproduces (rerun Phase 1 command)
- [ ] Regression test passes, or absence of correct seam documented
- [ ] All `[DEBUG-...]` instrumentation removed (grep prefix)
- [ ] Throwaway prototypes/harnesses removed or clearly marked
- [ ] Correct hypothesis and fix recorded in commit/PR/memory (`lesson-review`); add a guard/rule if recurring

Check `.agents/memorys/pitfalls.md`, domain glossary and ADRs in the area for context.
