---
name: research-decide
tier: workflow
description: "Use as the default entry workflow for technical/product research that leads to a decision or design, combining cited research, design-tree questioning, domain language and ADR-ready documentation. Loads specialist skills only as each phase starts."
requires: [research, brainstorming, domain-modeling, documentation-and-adrs]
---

# Research Decide

Use this workflow entry for an unfamiliar technology/product question, multi-option comparison or design decision that needs evidence before commitment.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Research** — load ``research`` when gather high-trust primary sources and separate facts, inference and gaps in a concise cited report.
2. **Explore the design tree** — load ``brainstorming`` when work unresolved decision branches in rounds with recommended answers; facts are checked, decisions belong to the user.
3. **Clarify language and decision bar** — load ``domain-modeling`` when sharpen terms, invariants and whether an ADR or glossary update is warranted.
4. **Record the decision** — load ``documentation-and-adrs`` when write concise ADR/reference docs and keep links/mirrors in sync once the user confirms.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop before presenting inferred facts as evidence, acting on an unconfirmed design or writing docs for decisions that were not made.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
