---
name: review-change
tier: workflow
description: "Use as the default entry workflow for reviewing a code change or branch before merge, combining two-axis review, feedback verification, simplification and fresh verification evidence. Loads specialist skills only as each phase starts."
requires: [requesting-code-review, receiving-code-review, code-simplification, verification-before-completion]
---

# Review Change

Use this workflow entry for a diff, branch, feature or refactor that needs an evidence-backed review before merge or completion.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Pin scope** — load `requesting-code-review` to establish the fixed point, spec source and standards sources before dispatching reviewers.
2. **Review** — load `requesting-code-review` to run independent Standards and Spec review lenses; add specialist reviewers only when surfaces warrant.
3. **Triage and fix** — load `receiving-code-review` so each finding is verified against the code before changes; fix or record rationale with evidence.
4. **Simplify** — load `code-simplification` when review reveals avoidable complexity, duplication or dead code within the changed scope.
5. **Re-verify** — load `verification-before-completion` after fixes, before presenting the verdict or claiming the change is ready.

## MCP Triggers

- When available, use `local-codegraph` MCP for code exploration and `local-serena` MCP for semantic review; fall back to grep/read and native tools otherwise.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop if the fixed point/spec is missing, findings cannot be verified, or unresolved CRITICAL/HIGH blockers remain; do not rubber-stamp.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
