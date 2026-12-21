---
name: verification-before-completion
description: "Use before claiming work is complete, fixed, passing or ready to commit or merge. Requires running fresh verification commands and reading their output instead of relying on assumptions or previous runs."
---

# Verification Before Completion

**Iron law:** no completion claim without fresh verification evidence from the current state.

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
