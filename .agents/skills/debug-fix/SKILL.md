---
name: debug-fix
tier: workflow
description: "Use as the default entry workflow for diagnosing and fixing a bug, test failure, crash or regression with a tight red-capable diagnosis loop, regression test and fresh verification. Loads specialist skills only as each phase starts."
requires: [systematic-debugging, test-driven-development, verification-before-completion]
---

# Debug Fix

Use this workflow entry for unexpected behavior, a failing test, crash or regression that needs root-cause diagnosis and a verified fix.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Reproduce** — load ``systematic-debugging`` when first build a tight red-capable feedback loop and minimize the failure.
2. **Diagnose** — load ``systematic-debugging`` when rank falsifiable hypotheses, instrument one variable at a time and identify the root cause.
3. **Fix and lock in** — load ``test-driven-development`` when add a regression test at the correct seam before or with the minimal fix.
4. **Verify** — load ``verification-before-completion`` when after the fix, rerun focused and relevant checks and inspect fresh output.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop if the failure cannot be reproduced or minimized, instrumentation is unsafe, or available evidence contradicts the current hypothesis; gather evidence instead of guessing.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
