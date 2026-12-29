---
name: ui-delivery
tier: workflow
description: "Use as the default entry workflow for building or polishing a user interface, combining anti-template visual design, accessibility, real browser evidence and release readiness. Loads specialist skills only as each phase starts."
requires: [frontend-design, accessibility-engineering, browser-testing, verification-before-completion, shipping-and-launch]
---

# UI Delivery

Use this workflow entry for a new UI, restyle, dashboard, form or interaction that needs intentional visual direction and accessible browser verification.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Explore and define** — load `frontend-design` to establish style constraints, reference intent and a human-chosen visual direction before implementation.
2. **Build and review** — load `frontend-design` and `accessibility-engineering` to implement tokens/components and check semantic/keyboard/contrast constraints together.
3. **Browser evidence** — load `browser-testing` to verify real interactions, console/network state and key desktop/mobile screenshots.
4. **Verify** — load `verification-before-completion` after accessibility/browser fixes and before claiming ready.
5. **Release prep** — load `shipping-and-launch` when the UI change is release-facing or the user asks for launch readiness.

## MCP Triggers

- When available, use `local-playwright` MCP for browser verification and `local-codegraph`/`local-serena` MCP for code exploration and semantic edits; fall back to project tests, grep/read and native tools otherwise.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop for unresolved human taste/direction decisions, severe accessibility barriers or missing browser evidence on critical flows.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
