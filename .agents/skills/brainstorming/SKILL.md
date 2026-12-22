---
name: brainstorming
description: "Use before any creative or non-trivial implementation work such as new features, components, behavior changes or design decisions. Turns a rough request into an agreed design by exploring context, grilling through a design tree in rounds, asking focused questions with recommendations and presenting options before code is written."
---

# Brainstorming

Turn an idea into an agreed, testable design before writing code. Use a **grilling** interview when requirements or design choices are still fuzzy.

## Process

1. **Read context first**: inspect relevant files, docs, recent changes, memory decisions and existing constraints. Do not ask questions already answered by the repository.
2. **Restate the request**: state the goal, users, constraints and success criteria in your own words; name assumptions and unknowns.
3. **Grill in rounds** (see below): map decisions as a design tree and work the frontier of settled prerequisites. Ask independent questions together in a numbered round, each with your recommended answer, then wait for the user's answers before the next round.
4. **Explore 2-3 approaches**: compare trade-offs, risks, complexity and fit with existing architecture. Lead with a recommendation and explain why. Use `prototype` when a question needs a runnable answer (state model or look), and `domain-modeling` when terminology or a hard-to-reverse decision crystallizes.
5. **Present the design in small sections** (roughly 200-300 words each): architecture, components/boundaries, data flow, error handling, testing and out-of-scope items. Ask for confirmation as you go.
6. **Record the agreed design** when the project uses design docs (for example `docs/plans/YYYY-MM-DD-<topic>-design.md`) or `.agents/memorys/decisions.md`. Update `GLOSSARY.md`/ADRs inline through `domain-modeling` when concepts resolve. Only write files when authorized.
7. **Stop at approval**: do not start implementation until the owner approves the design or explicitly asks you to proceed, and the design frontier is empty.

## Grilling Mode: Design Tree

- **Design tree**: every decision branches into decisions that depend on it. The **frontier** is every open decision whose prerequisites are already settled.
- **Rounds**: ask the whole frontier in one round, numbered and titled. Give each question a recommended answer; word it so "yes" accepts the recommendation. Wait for answers before recomputing the next frontier. Questions depending on open questions move to a later round.
- **Facts vs decisions**: looking up facts (files, commands, docs, external sources) is the agent's job; dispatch a fresh-context subagent or inspect directly. Decisions are the user's; put each to them and wait.
- **Completion**: the session is done when the frontier is empty: every branch visited, every fact looked up, nothing silently assumed. Do not act on the design until the user confirms shared understanding.
- **External knowledge gaps**: when a needed fact lives with another person, do not guess or interview the wrong person. Draft a short discovery questionnaire for the recipient (purpose/decision, context paragraph, most-important-first single-idea questions with answer stubs and optional why-it-matters, catch-all) and continue when answers arrive.

## Principles

- YAGNI: remove speculative features and abstractions from the design.
- Prefer the simplest approach that meets requirements and fits existing patterns.
- Surface risks, migration/compatibility costs and verification strategy early.
- Ask about product/behavior defaults that are not specified; do not silently choose them.
- Avoid leading questions that hide trade-offs; mark assumptions clearly.

## Output

A short design summary with: goal, non-goals, chosen approach, alternatives considered, affected components, test/verification plan and open questions. Then hand off to `writing-plans` or `using-git-worktrees` if implementation is approved.
