---
name: expert-panel-review
description: "Use when a plan, decision, design or material conclusion needs bounded independent multi-role review with preserved disagreement. Runs isolated lens passes, applies a complexity gate, freezes severity/evidence/confidence and merges without forcing consensus."
---

# Expert Panel Review — Bounded Multi-Role Review Engine

Review one artifact: a plan, decision, design or material conclusion. The goal is independent lenses and preserved disagreement, not decorative consensus.

## Philosophy

The value of a panel is independence, not headcount. When several roles reach the same verdict from the same model context, notes and framing, that is not multiple independent checks — it is one opinion copied several times (the consensus illusion). The mechanisms below exist to manufacture and protect real perspective difference.

This engine is the reusable executor for multi-role review steps in workflows such as `think-before-act`, `doc-audit` and `repo-audit`. A caller supplies only its domain roster (which lenses, which scope); isolation discipline, the degradation track and merge rules live here.

## Boundary

| Need | Use instead |
|---|---|
| Whether to act at all | `think-before-act` |
| Audit a document corpus | `doc-audit` |
| Whole-repo health | `repo-audit` |
| Present options one by one for an owner ruling | `adjudication-walkthrough` |
| Ordinary diff review | `requesting-code-review` / `review-change` |

Use `skill-router` and skill descriptions as the trigger-boundary source when intent is ambiguous.

## Complexity Gate

| Item | Panel |
|---|---|
| Trivial / reversible / one-file | Core two roles, one pass, or route to `think-before-act` |
| Standard | Core two plus one scenario lens |
| Deep / cross-module / irreversible | Core two plus two or three scenario lenses |
| Maximum | Five roles; record why the cap was reached |

Before opening a panel, write the artifact scope, three to five acceptance criteria and the role roster. Let the user add or remove roles.

### Core Roles

- **Correctness reviewer**: technical validity, hidden dependencies, failure paths and compatibility.
- **Evidence reviewer / devil's advocate**: attack unsupported claims, missing commands, absent acceptance criteria and optimistic assumptions.

Scenario lenses may include security, ABI compatibility, operations, docs or performance. Reuse an existing skill or role as the lens only when it is mounted and relevant. Each lens uses `decision-lenses` as its shared baseline and declares its evidence caliber (in-repo first-hand, live-web first-hand with URL/date/scope, or model knowledge).

## Execution Tracks

### Parallel Track

Use subagent/team tools when available. Members are read-only and must not write files or git state.

### Sequential Track

Use one context in separate role passes when the host has no subagent facility. Declare that this isolation is weaker than separate contexts and do not call the result independently verified. This is not a reduced version of the review: a large audit on such a host runs exactly this track. Each lens freezes its own conclusions first, cites `file:line` evidence, does not anchor on the previous lens's findings, and only then does the lead run the merge pass.

### Isolation Rules

- A pass sees only the artifact, its lens and shared acceptance criteria.
- Do not expose one role's draft or conclusion to the next role before the merge pass.
- Freeze each role's conclusion, evidence, confidence and uncovered items.
- After all roles freeze, run one merge pass.

## Merge Pass

1. Group findings by severity and check each against cited evidence.
2. Keep disagreements visible: record which lens held which position and why, instead of smoothing them into consensus.
3. Separate blockers, high/medium/low findings and uncovered items from owner-pending decisions.
4. End with recommended next actions, the decision owner when needed, and the boundary rows that were used.

## Output

Report findings with severity, evidence and confidence. Preserve unresolved disagreement verbatim enough for the user to adjudicate. End with recommended next actions and the boundary rows that were used. Do not force consensus.

Recommended output shape:

- Scope and acceptance criteria
- Complexity gate and role roster (including why the cap was reached)
- Per-lens frozen findings: severity, `file:line`, confidence, uncovered items
- Preserved disagreements and owner-pending rulings
- Merge summary, next actions and boundary rows used

## Stop Conditions

- Stop and mark pending when a finding depends on an owner-only decision or missing evidence.
- If the panel cannot reach independent evidence (for example sequential host without isolation discipline), label the track's confidence accordingly.
- Never rewrite the reviewed artifact during a review pass.
