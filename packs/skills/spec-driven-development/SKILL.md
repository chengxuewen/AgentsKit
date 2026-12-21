---
name: spec-driven-development
description: "Use before starting a new project, feature or significant change when requirements are not yet written down or need a durable implementation contract. Produces a concise PRD/spec with goals, non-goals, commands, structure, testing and acceptance criteria before code is written."
---

# Spec-Driven Development

Write down what is being built and how it will be proven before implementation.

## Process

1. **Clarify the ask**: identify users, problem, success metrics, constraints, non-goals and unknowns. Ask questions when missing information would change scope.
2. **Inspect the repository**: existing architecture, commands, coding conventions, test setup, docs/ADRs and memory decisions/pitfalls.
3. **Write the spec** (default `docs/specs/YYYY-MM-DD-<topic>.md` unless the project specifies another path) covering:
   - Objective and success criteria (measurable)
   - Non-goals / out of scope
   - User flows and edge cases
   - Interfaces/contracts and data changes
   - Commands: install, run, test, lint/typecheck, build
   - Directory/file structure and code style references
   - Testing strategy, boundaries and acceptance checklist
   - Risks, migration/rollback and open questions
4. **Review before coding**: present the spec for approval when required by project rules; resolve contradictions and ambiguity first.
5. **Derive work**: hand off to `writing-plans` or `incremental-implementation`; link tasks and tests back to spec requirements.
6. **Keep it alive**: update the spec when scope/contracts change; record significant decisions in ADRs/memory.

## Guardrails

- Do not invent requirements or acceptance criteria silently; mark assumptions and open questions.
- Keep the spec concise and verifiable; attach evidence/links rather than duplicating large docs.
- For small, well-understood fixes, use a brief requirement + test instead of heavy ceremony.
