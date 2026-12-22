---
name: codebase-design
description: "Use when designing or improving a module's interface, finding deepening opportunities, deciding where a seam goes, making code more testable or AI-navigable, or whenever deep-module vocabulary is needed. Defines modules, interfaces, depth, seams, adapters, leverage and locality, with a deepening survey and design-it-twice workflow."
---

# Codebase Design

Design **deep modules**: a lot of behavior behind a small interface, placed at a clean seam, testable through that interface. Aim for leverage for callers, locality for maintainers and testability for everyone.

## Vocabulary (use these terms exactly)

- **Module**: anything with an interface and an implementation (function, class, package, tier-spanning slice). Avoid "unit/component/service".
- **Interface**: everything a caller must know to use the module correctly: type signature, invariants, ordering, error modes, required configuration, performance characteristics. Avoid "API/signature" for the full meaning.
- **Implementation**: what is inside a module. **Adapter**: a concrete thing satisfying an interface at a seam (role, not substance).
- **Depth**: leverage at the interface — behavior callers/tests can exercise per unit of interface they must learn. **Deep** = large behavior behind small interface; **shallow** = interface nearly as complex as implementation.
- **Seam** (Feathers): location where you can alter behavior without editing in that place; where a module's interface lives. Avoid "boundary" (overloaded with DDD bounded context).
- **Leverage**: what callers get from depth (capability per interface unit). **Locality**: what maintainers get (change/bugs/knowledge/verification concentrate in one place).

## Principles

- **Depth is a property of the interface, not the implementation.** Internal parts can be small/mockable/swappable without exposing them; modules can have internal seams for their own tests and one external seam at the interface.
- **Deletion test**: imagine deleting the module. If complexity vanishes, it was a pass-through; if complexity reappears across N callers, it earned its keep.
- **The interface is the test surface.** Callers and tests cross the same seam; testing past the interface suggests wrong shape.
- **One adapter = hypothetical seam; two adapters = real seam.** Don't introduce a port/seam unless something actually varies across it.
- **Design for testability**: accept dependencies rather than creating them; return results instead of producing hidden side effects; keep surface area small. Prefer domain vocabulary from `GLOSSARY.md` for module/interface names.
- **Avoid rejected framings**: don't define depth as implementation-lines/interface-lines ratio (rewards padding); don't use "interface" to mean just a keyword; say seam/interface rather than boundary.

## Deepening a Candidate

1. Classify dependencies: in-process (pure/in-memory -> merge and test through new interface); local-substitutable (test stand-in exists -> test with stand-in, seam internal); remote-but-owned (define port at seam, production + test adapters); true external (inject port, mock adapter in tests).
2. Collapse shallow wrappers into a deeper module, hiding implementation behind a smaller interface.
3. **Replace, don't layer tests**: delete obsolete unit tests of shallow internals; write tests at the deepened interface asserting observable behavior that survives internal refactors.
4. Keep seams honest: do not expose internal seams through the interface just because tests use them.

## Design It Twice (Alternative Interfaces)

When exploring a module shape, frame the problem space first (constraints, dependency category, illustrative sketch), then spawn 3+ fresh parallel subagents, each producing a **radically different** interface under different constraints:
- minimize interface (1-3 entry points, maximize leverage);
- maximize flexibility for many use cases;
- optimize default case for most common caller;
- ports & adapters for cross-seam dependencies.

Each returns interface signature/invariants/error modes, usage example, what implementation hides, dependency/adapters, trade-offs. Present designs sequentially, compare on **depth**, **locality** and **seam placement**, then give an opinionated recommendation/hybrid.

## Periodic Deepening Survey

Run as a lightweight survey (use `repo-audit`/`code-simplification` tools when available), not a rescue:
1. Scope before scanning (YAGNI): follow user-named area or recent git hot spots; read `GLOSSARY.md` and relevant ADRs first.
2. Walk the code in a fresh context: note friction where understanding a concept spans many small modules, modules are shallow, pure helpers only exist for testability while bugs hide in callers, modules leak across seams, or untested/hard-to-test areas.
3. Apply the deletion test to shallow suspects. Note ADR conflicts only if friction is real enough to reconsider; mark clearly.
4. Present candidates (file/module, problem, proposed change, benefits in locality/leverage/testing, before/after sketch, recommendation strength Strong/Worth exploring/Speculative) and a top recommendation. Do **not** propose detailed interfaces yet.
5. Once the human picks one, use `brainstorming`/`domain-modeling`/`api-interface-design` to grill the decision; offer an ADR only for load-bearing rejected candidates; use design-it-twice for interface alternatives.

## Output

For design work: module/interface vocabulary, constraints, recommended interface and what it hides, dependency/adapter plan, test strategy at the seam, trade-offs/residual risks. For surveys: ranked candidates with evidence and a top recommendation, no code modifications unless explicitly authorized.
