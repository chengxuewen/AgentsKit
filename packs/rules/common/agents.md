# Agent Orchestration (common)

## Delegation

- Delegate when work has independent domains, needs a clean context, spans multiple files or benefits from specialized review.
- Give each delegate a clear goal, scope, constraints, relevant files, acceptance criteria and expected output format.
- Do not delegate the same overlapping file changes to parallel writers. Read-only reviewers may run in parallel.
- Read-only roles must deny edit/write/shell tools; never grant them execution paths that bypass restrictions.

## Parallelism

Run independent investigations/checks in parallel (for example security review, test audit and performance review). Keep dependent steps sequential. Collect and deduplicate findings before acting.

## Confirmation and Safety

- Before executing a multi-step plan, present it and get explicit approval; do not treat a TODO directive or silence as approval.
- For destructive, irreversible or external actions, ask first with concrete options and rollback.
- Treat subagent output as evidence to verify; check file:line references and run tests rather than trusting success reports.

## Memory Updates

Update `.agents/memorys/` when phases finish, architecture/conventions change, decisions are made, pitfalls are discovered or backlog changes. Use the project's memory formats and keep entries concise and linked to evidence.

## Multi-Perspective Review

For high-risk changes, use split perspectives: correctness/requirements, security, performance, tests, docs/consistency and redundancy/dead code. Require each reviewer to state scope, evidence, severity and unknowns.
