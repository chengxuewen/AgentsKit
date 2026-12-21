---
name: think-before-act
description: "Use before any non-trivial action such as debugging, testing, implementing, refactoring, fixing configuration or upgrading dependencies, especially when failures are silent, environment-specific or contradict documentation. Investigates first, presents options and waits for approval instead of acting rashly."
---

# Think Before Act

Investigate -> present options -> get approval -> execute -> verify.

## Trigger and Levels

| Level | Criteria | Flow |
|---|---|---|
| Trivial | Reversible, single file, no interface/build/dependency/behavior risk | Do it, explain briefly, verify |
| Standard | Multi-file, interface/build/dependency change, uncertain root cause, irreversible or architecture-level | Research -> options -> approval |
| Urgent | Owner explicitly asks to fix first and report later (production outage/data loss) | Act safely, then report evidence and follow-up |

## Research Questions

1. What do official docs/tool help say? Look it up if unsure; do not guess APIs.
2. Has this project seen this before? Check `.agents/memorys/` and git history.
3. Is there a known community/project pattern? Search the exact error/requirement.
4. Why did the last attempt fail? If unexplained, stop and investigate before another attempt.
5. What are the options, trade-offs and rollback?

## Process

1. Gather minimal facts and reproduce/confirm the problem.
2. Present 2-3 options with recommendation, risks and verification; wait for explicit approval for standard/irreversible work.
3. Execute in small verified steps; stop on failed verification and re-investigate instead of stacking fixes.
4. Record decisions/pitfalls in `.agents/memorys/` and update docs when behavior changes.

## Anti-Patterns

Guessing APIs from memory, changing multiple variables at once, repeating a failed fix, skipping approval because "it is obvious", or claiming success without verification.
