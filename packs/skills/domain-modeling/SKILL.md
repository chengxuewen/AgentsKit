---
name: domain-modeling
description: "Use when a project has ambiguous or inconsistent terminology, complex business rules or shallow modules that are hard to change. Builds and sharpens a shared domain glossary, challenges terms with edge cases, and guides deeper module boundaries and ADRs."
---

# Domain Modeling

Invest in the language and seams of the system so every change is easier to reason about.

## 1. Build a Shared Language

- Locate or create `GLOSSARY.md` (or the project's domain doc) with canonical terms and short definitions.
- Read code, docs, tests and user-facing copy to gather existing terms; flag synonyms, acronyms and conflicting names.
- For each important term, ask: what does it mean, what is it not, what are its states/invariants, who owns it?
- Prefer the shortest precise term; update code/docs/tests consistently after confirmation.

## 2. Stress-Test the Model

Use concrete scenarios and edge cases to challenge the model:
- boundary cases, invalid states, lifecycle transitions, concurrency, permissions and data ownership;
- ambiguous terms that mean different things in different contexts;
- missing concepts causing conditionals/duplicated rules in code.

Record hard-to-reverse semantic decisions as ADRs (`documentation-and-adrs`).

## 3. Deep Module Design

- Prefer modules with a small, stable interface hiding substantial behavior; avoid shallow pass-through wrappers.
- Place seams where change is likely (external services, storage, protocols) and keep domain rules independent of frameworks.
- Make invalid states hard to represent; validate at boundaries and keep domain logic testable without I/O.
- Check call sites and tests to confirm the model reduces complexity rather than adding ceremony.

## Output

A short model summary: glossary changes, key invariants/states, affected modules/files, edge cases, decisions needing confirmation and suggested next refactor slice. Do not rename public concepts or restructure code without approval.
