---
name: domain-modeling
description: "Use when a project has ambiguous or inconsistent terminology, complex business rules or shallow module boundaries that are hard to change. Actively sharpens the shared domain glossary, challenges terms with edge cases, records hard-to-reverse ADRs and guides deeper module seams."
---

# Domain Modeling

Actively build and sharpen the project's domain model while designing: challenge terms, invent edge-case scenarios, and write the glossary/decisions down as they crystallize.

## Build and Sharpen the Glossary

- **File layout**: single-context repos use root `GLOSSARY.md`; multi-context repos use `GLOSSARY-MAP.md` listing each context's glossary and relationships. Create files lazily when the first term is resolved; follow the project's existing path if it has one.
- **Entry format**: bold canonical term, 1-2 sentence definition of what it IS (not what it does), and `_Avoid_: ...` for competing synonyms. Bold other glossary terms inside definitions. Group related terms when natural.
- **Keep it domain-only**: exclude general programming concepts, implementation details, specs and scratch notes. If a term isn't unique to this project's context, leave it out.
- **Challenge against reality**: when the user uses a term that conflicts with the glossary, call it out immediately; when language is vague/overloaded, propose a precise canonical term ("do you mean the Customer or the User?"). Cross-check stated behavior against code/tests and surface contradictions.
- **Update inline**: when a term is resolved, update `GLOSSARY.md` right there instead of batching. Keep code/docs/tests aligned with the agreed vocabulary; rename public concepts only with approval.

## Stress-Test the Model

Use concrete scenarios and edge cases to test boundaries:
- invalid states, lifecycle transitions, concurrency, permissions and data ownership;
- ambiguous terms meaning different things in different contexts;
- missing concepts causing conditionals or duplicated rules in code.

## Offer ADRs Selectively

Follow the project's ADR location/format (for example `docs/adr/`). Offer or record an ADR only when all three are true:

1. **Hard to reverse** — changing your mind later has meaningful cost.
2. **Surprising without context** — a future reader will wonder why it was done this way.
3. **A real trade-off** — genuine alternatives existed and one was chosen for specific reasons.

If any is missing, skip the ADR. When a decision changes, record the new decision and reference/deprecate the old one; keep the rationale (why), not a restatement of code.

## Deep Module Boundaries

- Prefer modules with a small, stable interface hiding substantial behavior; avoid shallow pass-through wrappers. Use `codebase-design` for the shared deep-module/seam/adapter vocabulary.
- Place seams where change is likely (external services, storage, protocols) and keep domain rules independent of frameworks.
- Make invalid states hard to represent; validate at boundaries and keep domain logic testable without I/O.
- Check call sites and tests to confirm the model reduces complexity rather than adding ceremony.

## Output

A short model summary: glossary changes, key invariants/states, affected modules/files, edge cases, decisions needing confirmation and suggested next refactor slice. Do not rename public concepts or restructure code without approval.
