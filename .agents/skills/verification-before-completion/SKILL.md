---
name: verification-before-completion
description: "Use before planning or claiming work is complete, fixed, passing or ready to commit or merge. Plans a credible evidence path (claim, uncertainty, failure modes, verification affordance/budget) and requires running fresh verification commands and reading their output instead of assumptions or previous runs."
---

# Verification Before Completion

**Iron law:** no completion claim without fresh verification evidence from the current state.

## Verification Planning: Build the Evidence Path

Before non-trivial implementation, decide how this system can reveal the truth of this particular change:

1. **Frame the claim**: state the behavior that must become true, conditions that could make a confident conclusion wrong, what must change/remain true, boundary crossings and the most important failure modes.
2. **Design the evidence path**: derive alternatives from the system itself (inputs, observable effects, state transitions, invariants, artifacts, repeatability); choose the trustworthy path with proportionate cost/safety, and note a weaker/stronger fallback.
3. **Budget**: list distinct claims, one owner per claim, minimum non-duplicative evidence covering boundaries; reuse evidence only while code/inputs/environment/state remain valid; broaden only when justified.
4. **Affordance**: when truth is too indirect/ambiguous, add the smallest verification affordance that makes state controllable, observable, repeatable and diagnosable (temporary vs durable lifecycle explicit); ask before persistent diagnostics/dependencies.
5. **Research unknown paths**: verify unfamiliar dependency/framework facilities against primary docs/experiments instead of assuming.
6. **Close the path**: report whether the claim was established/limited/refuted, distinguish facts from remaining uncertainty.

## Gate

1. **Identify** the exact command(s) that prove the claim.
2. **Run** the complete relevant command(s) fresh (no truncation that hides failures).
3. **Read** full output, exit code and failure counts; check warnings relevant to the change.
4. **Compare** with the requirement/plan line by line.
5. **Report** the claim only with the command and observed result; if it fails or is partial, state that plainly.

## Claim -> Required Evidence

| Claim | Required evidence |
|---|---|
| Tests pass | Fresh test output with 0 failures for the relevant suite |
| Lint/format/typecheck clean | Fresh command output with exit 0 |
| Build succeeds | Fresh build command exiting 0 |
| Bug fixed | Regression test that failed before and passes now, plus original symptom check |
| Feature complete | Requirement checklist + tests + runtime verification |
| Generated files synced | Sync/check command confirming drift-free output |
| No secrets leaked | Scan output clean with scope stated |

## Red Flags

- "Should/probably/seems to work", "I already ran it earlier" -> run again.
- Partial test sample or checking only the last command in a pipeline -> verify the real exit status.
- Trusting a subagent's success report without inspecting files/tests -> inspect evidence.
- Claiming done before docs/generated files/memory are updated as required.
