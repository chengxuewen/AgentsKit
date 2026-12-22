---
name: session-diagnosis
description: "Use after a failed, looping, over-budget or disappointing agent session to determine what went wrong and prevent recurrence. Reads transcript/tool evidence, reconstructs a timeline, identifies root causes and records corrective actions in memory and skills/rules."
---

# Session Diagnosis

Treat a bad session like a production incident: collect evidence, find root causes, prevent recurrence.

## Evidence Standard

- Every finding cites `path:line`, command output or transcript excerpt; no citation, no finding. Never invent numbers (tokens/time/counts) — compute them from the transcript or a command you ran.
- Treat session transcripts as read-only evidence: never modify, move or delete them. Distinguish actual human prompts from tool results/system reminders/compacted summaries; in subagent transcripts the "user" may be the parent agent.
- Redact secrets/PII before sharing or attaching artifacts; get approval for the exact redacted text/archive before posting externally.

## Process

1. **Scope and evidence**: identify the session/task, expected outcome, constraints and transcript/tool logs available. Do not rely only on the agent's own summary; inspect actual commands, diffs and outputs.
2. **Timeline**: reconstruct key steps, decisions, tool calls, failures and user corrections.
3. **Root-cause categories**: inspect:
   - skill not discovered/triggered or wrong skill loaded;
   - unclear/missing requirements or approval gate skipped;
   - insufficient context, stale docs or ignored memory;
   - wrong tool/command, environment/platform mismatch;
   - verification skipped, tests weakened or false completion claim;
   - orchestration cost/looping/over-delegation.
4. **Findings**: for each root cause cite file:line, command output or transcript excerpt; separate facts from hypotheses.
5. **Corrective actions**: improve the specific skill description/steps, rule, role output contract, test/gate or environment setup; add a pitfall/lesson entry with verification.
6. **Validate**: re-run/review against a similar task or checklist; confirm the change addresses the root cause without adding bloat.

## Output

Summary of what happened, timeline, root causes with evidence, actions taken/proposed, validation and residual uncertainty. No blame; focus on system/instructions/evidence.
