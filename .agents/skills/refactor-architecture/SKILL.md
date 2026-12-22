---
name: refactor-architecture
tier: workflow
description: "Use as the default entry workflow for simplifying code or reshaping module boundaries, combining deepening surveys, behavior-preserving slices and verification. Loads specialist skills only as each phase starts."
requires: [codebase-design, code-simplification, incremental-implementation, verification-before-completion]
---

# Refactor Architecture

Use this workflow entry for duplication, shallow modules, tangled boundaries or hard-to-change code that needs behavior-preserving restructuring.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Map scope** — load ``codebase-design`` when clarify the named area, glossary/ADRs and module interfaces before proposing changes.
2. **Simplify and deepen** — load ``code-simplification`` when apply Chesterton's Fence, deletion tests and scope checks; present candidates before large interface changes.
3. **Refactor in slices** — load ``incremental-implementation`` when make one behavior-preserving slice at a time with immediate verification.
4. **Verify** — load ``verification-before-completion`` when after each risky slice and before claiming completion.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop before deleting unfamiliar safeguards, changing public contracts without approval or starting a redesign whose rationale is not agreed.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
