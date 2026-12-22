---
name: lesson-review
description: "Use at the end of a long or difficult debugging/implementation session, after repeated failures or user corrections, when asked for a retrospective/retro, or when asked to update memory. Extracts lessons and agent-environment improvements (navigation, automated checks, standards, steering, tooling, information access) and writes concise actionable entries to .agents/memorys/ and rules."
---

# Lesson Review

Batch extraction complements instant capture in `common/lesson-memory.md`: find missed lessons, classify them, improve the agent environment and prevent repetition.

## Step 1: Scan the Session

Look at primary evidence (commands, diffs, outputs, corrections; not just your summary): build/test failures, failed attempts before root cause, user corrections/preferences, unexpected discoveries, long investigations, edit/merge accidents, tooling/environment pitfalls, wasted/expensive calls and missing information.

## Step 2: Extract Each Lesson and Environment Candidate

For each issue answer:
1. What went wrong (symptom)?
2. Why (root cause)?
3. What is the correct approach (smallest reliable fix)?
4. How to prevent it (command/check/rule/blocking condition)?
5. Where does it belong?

Also run a **retrospective on the agent environment**, not just the code:

| Category | Ask | Action |
|---|---|---|
| Navigation | Did finding the right file/concept take long? Hidden dependencies? | Add a navigation/context pointer in AGENTS/docs |
| Automated checks | Could a lint/type/test/filesystem/CI guardrail catch this? Is an existing check unwired or broken? | Prefer deterministic check/hook/CI job over prose |
| Coding standards | Did a reviewer miss a rule? Mechanical pattern vs judgement call? | Mechanical -> deterministic check; judgement -> standards/rule |
| Steering files | Is AGENTS/rules bloated, stale or full of no-ops? | Prune, move to references, remove no-op instructions |
| Tool economy | Expensive/inefficient tool calls? Missing CLI/MCP/log access? | Streamline command/tooling or add read-only access |
| Information access | Was crucial runtime/log/service info unavailable? | Add safe log access, fixtures, local scripts |

Rule of thumb: implementation agents carry high context pressure; review agents see the diff and should enforce standards. Prefer fixing the environment/guardrail over adding another reminder the implementation agent must remember.

## Step 3: Write to the Right Place

| Target | Content | Format |
|---|---|---|
| `.agents/memorys/pitfalls.md` | Symptom, root cause, fix, verification, prevention | `## PIT-<n>: <title> (<date>)` |
| `.agents/memorys/decisions.md` | Durable architecture/process choice + trade-offs | decision/ADR entry |
| `.agents/memorys/conventions.md` | Reusable rule/preference | short rule + check |
| `.agents/rules/` | Mechanical guard for recurring/high-cost issue | numbered rule + command |
| `.agents/memorys/backlog.md` | Follow-up engineering work | prioritized item |
| Skill/doc/environment files | Fix wrong/missing guidance or automation found by retro | targeted edit + verification |

## Step 4: Quality Check and Report

- Search existing memory first; update/merge instead of duplicating.
- Prefer concrete commands and pass/fail conditions over "be careful".
- Trivial one-line fixes may use a one-line capture; high-cost/repeated issues deserve a gate/rule or automated check.
- Present environment candidates to the user ordered by severity; apply only when authorized.
- Report which files were updated and which lessons were skipped as non-reusable.
