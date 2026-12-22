---
name: docs-governance
tier: workflow
description: "Use as the default entry workflow for auditing or evolving project docs, ADRs, memory and agent governance, combining doc/repo audits, documentation rules and governance maintenance. Loads specialist skills only as each phase starts."
requires: [documentation-and-adrs, doc-audit, repo-audit, self-governance]
---

# Docs Governance

Use this workflow entry for documentation/ADR/memory consistency work, repository or `.agents/` governance audits, or preset/skill maintenance.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Audit** — load ``doc-audit` / `repo-audit`` when gather evidence-backed findings across docs, decisions, structure, tests and generated layers.
2. **Decide and document** — load ``documentation-and-adrs`` when turn confirmed decisions or behavior changes into concise docs/ADRs and keep English/zh-CN mirrors and links aligned.
3. **Maintain governance** — load ``self-governance`` when update `.agents/`, presets, generated layers, locks and validation gates safely.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop before rewriting project memory/ADRs without evidence or changing generated/consumer-owned files outside the approved scope; report findings first when asked for an audit.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
