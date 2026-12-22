---
name: receiving-code-review
description: "Use when receiving code review feedback or review findings before implementing changes. Requires verifying feedback technically against the codebase rather than blindly agreeing or implementing."
---

# Receiving Code Review

**Principle:** verify before implementing; technical correctness over social comfort. Do not perform agreement.

## Response Pattern

1. **Read completely** without reacting; list every item.
2. **Restate** the technical requirement in your own words; ask about unclear or ambiguous items before changing anything (items are often related).
3. **Verify** each claim against the current code, tests and requirements; reproduce where possible.
4. **Evaluate** whether it is correct for this codebase/plan; distinguish real bugs from preference or incorrect advice.
5. **Respond** concisely: acknowledge verified issues, explain reasoned pushback with evidence.
6. **Implement** one item at a time with focused tests; do not bundle unrelated changes.

## Guardrails

- Never say "You're absolutely right" or agree performatively; state what you verified.
- If feedback conflicts with the approved plan, surface the conflict to the owner/planner instead of guessing.
- If a finding is based on stale/misread code, show the actual file:line evidence and ask how to proceed.
- Rerun relevant checks after fixes and report actual results; keep an item checklist so nothing is dropped.
