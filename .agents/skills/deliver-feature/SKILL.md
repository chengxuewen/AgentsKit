---
name: deliver-feature
tier: workflow
description: "Use as the default entry workflow for delivering a feature or product change end to end, from design/spec and plan through small verified implementation slices, review-ready verification and release readiness. Loads specialist skills only as each phase starts."
requires: [brainstorming, spec-driven-development, writing-plans, incremental-implementation, test-driven-development, verification-before-completion, shipping-and-launch]
---

# Deliver Feature

Use this workflow entry for a feature, behavior change or product slice that should move from idea to verified delivery.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Frame and spec** — load `brainstorming` then `spec-driven-development` when the problem, constraints or acceptance criteria are unclear or the change is non-trivial.
2. **Plan slices** — load `writing-plans` when requirements/design are agreed and the change spans multiple steps or files.
3. **Implement** — load `incremental-implementation` and `test-driven-development` to build and test thin slices, verifying each one.
4. **Verify** — load `verification-before-completion` before claiming complete or asking for review.
5. **Release prep** — load `shipping-and-launch` when the change is release-facing or the user asks for launch readiness.

## MCP Triggers

- When available, use `local-codegraph` MCP for code exploration and `local-serena` MCP for semantic edits; use Playwright MCP for browser verification when relevant. Fall back to grep/read, native edit tools and project tests otherwise.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop for missing acceptance criteria, unapproved architecture/dependency/destructive changes, repeated verification failure or release actions without approval.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
