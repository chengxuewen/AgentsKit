---
name: adjudication-walkthrough
description: "Use when multiple design, governance or process choices need explicit owner adjudication one decision at a time before implementation. Walks each decision with evidence, options, trade-offs, recommendation and a recorded ruling, separating owner-only approvals from delegated defaults."
---

# Adjudication Walkthrough

Run a structured, one-decision-at-a-time adjudication when a change has several cross-cutting choices that should not be decided all at once or silently.

## Inputs

- Decision scope and constraints (non-goals, deadlines, compatibility limits, touched repos).
- Evidence: current implementation, protocol/ADRs, tests, command outputs and upstream docs.
- Decision owner and which choices are owner-only (legal/license, publication permissions, irreversible contracts or policy).

## Workflow

1. **Frame the decision set**: list decisions with IDs, context, dependencies and whether they are reversible. Separate facts from assumptions.
2. **Classify authority**: mark each item as owner-required, delegated default or safe technical fix. Never decide owner-only items on the owner's behalf; surface them explicitly.
3. **Present one decision per round**: state the question, viable options, trade-offs, evidence and a clear recommendation (or the smallest safe default) — avoid dumping all open questions at once unless the owner asks for a summary.
4. **Capture the ruling**: record accepted, rejected and deferred choices plus rationale in the decision log/ADR or protocol. Distinguish "accepted and implemented" from "accepted but deferred" and attach unlock conditions for deferred work.
5. **Propagate changes**: update protocol/ADR first for contract changes, then implementation, tests, English/zh-CN docs, memory and CHANGELOG; regenerate generated layers instead of hand-editing them.
6. **Verify and close**: run the project's checks/tests, summarize what was adopted, what remains owner-pending and what is deferred backlog.

## Output Format

- Decision ledger table: ID, decision, authority, ruling, status (implemented/deferred/pending owner), evidence.
- Per-round question with options and recommendation when interactive.
- Final summary listing owner-pending items separately from implemented changes.

## Stop Conditions and Obstacles

- Stop and ask the owner when a choice is owner-only, irreversible, breaking for consumers without migration, or lacks required evidence.
- Do not proceed on unresolved blockers; mark them pending instead of assuming approval.
- If requirements are ambiguous, reduce to the smallest reversible decision first.

## When Not to Use

- Single obvious bug fixes or mechanical edits with no competing design choices.
- Routine code review; use `code-review-board` or `requesting-code-review` instead.
- Low-stakes local preferences where no cross-cutting contract or owner authority is involved.
