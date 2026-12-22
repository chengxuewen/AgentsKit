---
name: executing-plans
description: "Use when an approved written implementation plan will be executed in the current session. Executes tasks in verified batches with review checkpoints and stops on blockers."
---

# Executing Plans

Execute an approved plan in small, verified batches rather than rushing through all tasks.

## Process

1. **Load and review**: read the full plan; check assumptions, dependencies and missing details. Raise concerns before starting if something is unclear or unsafe.
2. **Track tasks**: mark each task in progress/completed in the plan or task list. When tasks declare blocking edges, work the **frontier** (tasks whose blockers are done) and keep dependency order honest.
3. **Execute a batch** (default first 3 tasks):
   - follow each step in order;
   - run the specified verification after every change;
   - keep commits/logical checkpoints atomic where authorized;
   - if verification fails, stop and debug using `systematic-debugging` instead of stacking guesses.
4. **Report between batches**: show what changed, verification output and any new risks; ask for feedback/approval before the next batch when checkpoints are required.
5. **Stop and ask** immediately on missing dependencies, contradictory instructions, repeated test failures or scope changes.
6. **Finish**: run the full relevant test/check suite, verify plan completion line by line, summarize evidence and use `finishing-a-development-branch` when appropriate.

## Guardrails

- Do not skip tests because "the code looks right".
- Do not expand scope beyond the approved plan without confirmation.
- Do not claim completion without fresh command output (`verification-before-completion`).
- Record deviations and decisions in `.agents/memorys/` or the plan when they affect future work. Use fresh-context subagents when tasks are independent, and context pointers to plans/specs/commits instead of duplicating them.
- For wide mechanical refactors, execute expand -> migrate batches -> contract with green checkpoints rather than one giant change.
