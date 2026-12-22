---
name: brainstorming
description: "Use before any creative or non-trivial implementation work such as new features, components, behavior changes or design decisions. Turns a rough request into an agreed design by exploring context, asking focused questions and presenting options before code is written."
---

# Brainstorming

Turn an idea into an agreed, testable design before writing code.

## Process

1. **Read context first**: inspect relevant files, docs, recent changes, memory decisions and existing constraints. Do not ask questions already answered by the repository.
2. **Restate the request**: state the goal, users, constraints and success criteria in your own words; name assumptions and unknowns.
3. **Ask one question at a time** when an answer would change the design. Prefer concrete multiple-choice options when helpful, but do not force choices that are not mutually exclusive.
4. **Explore 2-3 approaches**: compare trade-offs, risks, complexity and fit with existing architecture. Lead with a recommendation and explain why.
5. **Present the design in small sections** (roughly 200-300 words each): architecture, components/boundaries, data flow, error handling, testing and out-of-scope items. Ask for confirmation as you go.
6. **Record the agreed design** when the project uses design docs (for example `docs/plans/YYYY-MM-DD-<topic>-design.md`) or `.agents/memorys/decisions.md`. Only write files when authorized.
7. **Stop at approval**: do not start implementation until the owner approves the design or explicitly asks you to proceed.

## Principles

- YAGNI: remove speculative features and abstractions from the design.
- Prefer the simplest approach that meets requirements and fits existing patterns.
- Surface risks, migration/compatibility costs and verification strategy early.
- Ask about product/behavior defaults that are not specified; do not silently choose them.

## Output

A short design summary with: goal, non-goals, chosen approach, alternatives considered, affected components, test/verification plan and open questions. Then hand off to `writing-plans` or `using-git-worktrees` if implementation is approved.
