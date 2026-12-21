---
name: lesson-review
description: "Use at the end of a long or difficult debugging/implementation session, after repeated failures or user corrections, or when asked to update memory. Systematically extracts lessons and writes concise, actionable entries to .agents/memorys/."
---

# Lesson Review

Batch extraction complements instant capture in `common/lesson-memory.md`: find missed lessons, classify them and prevent repetition.

## Step 1: Scan the Session

Look for: build/test failures, failed attempts before root cause, user corrections/preferences, unexpected discoveries, long investigations, edit/merge accidents and environment/tooling pitfalls.

## Step 2: Extract Each Lesson

For each item answer:
1. What went wrong (symptom)?
2. Why (root cause)?
3. What is the correct approach (smallest reliable fix)?
4. How to prevent it (command/check/rule/blocking condition)?
5. Where does it belong?

## Step 3: Write to the Right Place

| Target | Content | Format |
|---|---|---|
| `.agents/memorys/pitfalls.md` | Symptom, root cause, fix, verification, prevention | `## PIT-<n>: <title> (<date>)` |
| `.agents/memorys/decisions.md` | Durable architecture/process choice + trade-offs | decision/ADR entry |
| `.agents/memorys/conventions.md` | Reusable rule/preference | short rule + check |
| `.agents/rules/` | Mechanical guard for recurring/high-cost issue | numbered rule + command |
| `.agents/memorys/backlog.md` | Follow-up engineering work | prioritized item |

## Step 4: Quality Check

- Search existing memory first; update/merge instead of duplicating.
- Prefer concrete commands and pass/fail conditions over "be careful".
- Trivial one-line fixes may use a one-line capture; high-cost/repeated issues deserve a gate or rule.
- Report which files were updated and which lessons were skipped as non-reusable.
