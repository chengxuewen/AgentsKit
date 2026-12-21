---
name: dispatching-parallel-agents
description: "Use when facing two or more independent investigations or tasks with no shared mutable state. Splits work into focused domains and runs separate agents concurrently, then merges and verifies findings."
---

# Dispatching Parallel Agents

Run independent work concurrently only when domains do not interfere.

## When to Use

- Multiple unrelated failures, reviews or research questions can be understood independently.
- Each task has a clear scope and output format.
- No two agents will edit the same files or depend on each other's intermediate state.

Do not use for related failures, sequential dependencies, shared-state edits or when a single agent needs full-system context.

## Pattern

1. **Split by independent domain** (for example one test file, module, subsystem or review perspective per agent).
2. **Write a focused brief** for each agent: goal, allowed files, constraints, commands allowed, expected evidence/output and stop conditions.
3. **Run in parallel**; do not duplicate overlapping work.
4. **Collect and verify**: read outputs, inspect diffs/evidence, deduplicate findings and check disagreements.
5. **Integrate carefully**: apply fixes sequentially or in disjoint files; rerun tests after merging.

## Guardrails

- Read-only reviewers may run in parallel freely; writers only on disjoint scopes.
- Do not let agents mutate shared config, generated files, git state or memory files concurrently.
- Treat subagent results as untrusted until checked against code and command output.
- If a domain is blocked, report partial results instead of retrying endlessly.
