---
name: spec-driven-development
description: "Use before starting a new project, feature or significant change when requirements are not yet written down or need a durable implementation contract. Turns a rough idea into requirements, a technical design and an ordered task checklist with user stories, test seams, measurable acceptance criteria, commands and risks before code is written."
---

# Spec-Driven Development

Turn an idea into a small, traceable specification package before implementation.

## Process

1. **Clarify the ask**: identify users, problem, success metrics, constraints, non-goals and unknowns. Ask questions when missing information would change scope. If the user asks to capture an existing conversation or approved design, synthesize what is already known instead of interviewing again.
2. **Inspect the repository**: existing architecture, commands, coding conventions, test setup, docs/ADRs, domain glossary and memory decisions/pitfalls. Use the project's domain vocabulary throughout.
3. **Choose test seams**: identify the highest, fewest public seams where behavior can be tested; prefer existing seams to new ones. Confirm seam choices with the user before writing tests.
4. **Produce the specification package** under `docs/specs/YYYY-MM-DD-<topic>/` (or the project's tracker/doc convention):
   - `requirements.md`: problem statement (from the user's perspective); solution; goals and measurable success criteria; non-goals/out of scope; edge cases; constraints and assumptions; requirement IDs (`R1`, `R2`, ...); open questions. Include an exhaustive numbered user-story list (`As an <actor>, I want <feature>, so that <benefit>`).
   - `design.md`: architecture and module boundaries (use `codebase-design` vocabulary); data structures and API/interface contracts (`api-interface-design`); UI direction/prototype decisions (`frontend-design`/`prototype`) when applicable; dependency and migration/rollback plan; commands (install, run, test, lint/typecheck, build); directory/file map; risks and trade-offs. Record implementation decisions (modules, interfaces, schema, contracts, interactions) without brittle line numbers or code dumps; inline a decision-rich prototype snippet only when it states a decision more precisely than prose.
   - `tasks.md`: ordered, small implementation slices (`T1`, `T2`, ...) mapped to requirement IDs, each with expected files/seams, verification command and done criteria; include browser/runtime and release-readiness tasks when relevant.
   - Include `testing decisions`: what a good test means here (external behavior only), which modules/seams are tested, and prior-art test patterns; `out of scope` explicit boundaries.
5. **Review before coding**: present the package and stop for approval when required by project rules; resolve contradictions, missing acceptance criteria and open questions first. Mark assumptions explicitly instead of inventing requirements silently.
6. **Derive work**: hand off to `writing-plans` or `incremental-implementation`; keep task IDs, tests and commits linked back to requirements. Publish to an issue tracker only when configured and authorized.
7. **Keep it alive**: update requirements/design/tasks when scope or contracts change; record significant architecture decisions in ADRs/memory.

## Guardrails

- For small, well-understood fixes, use a brief requirement + regression test instead of a full three-document package.
- Keep the package concise and verifiable; link to existing docs rather than duplicating large content.
- Separate requirements (what/why) from design (how) and tasks (order of work) so scope changes do not silently rewrite acceptance criteria.
- A requirement is not done until its acceptance criteria and verification evidence are checked.
