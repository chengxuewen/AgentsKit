# ADR-0034: Port mattpocock/skills Engineering Disciplines

- Status: Accepted (2026-12-22, owner-requested research and preset refinement)
- Source analyzed: [mattpocock/skills](https://github.com/mattpocock/skills) (MIT) at commit `6634aff3416b6cd9cc6ac825ab68349096ff35eb`
- Related: [ADR-0017](0017-built-in-preset-library.md), [ADR-0018](0018-preset-expansion-phase-two.md), [ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md), [ADR-0032](0032-solo-product-delivery-workflow-presets.md), [ADR-0033](0033-anti-ai-template-visual-design-workflow.md), [docs/09-preset-landscape.md](../09-preset-landscape.md)

## Context

The `mattpocock/skills` repository distills repeatable engineering discipline into small composable skills. Auditing its promoted `engineering/` and `productivity/` skills showed several high-leverage mechanics that AgentsKit's related skills either lacked or stated more weakly:

- Grilling as a design-tree interview in rounds over the **frontier**, with a recommended answer per question and a clear split between facts (agent looks up) and decisions (user owns).
- A strict domain glossary format (`GLOSSARY.md` / `GLOSSARY-MAP.md`, `_Avoid_`, domain-only, inline updates) and a three-part bar for offering ADRs.
- Specs/tickets as durable contracts: user stories, test seams chosen up front, implementation/testing decisions without brittle file paths, tracer-bullet vertical slices with blocking edges, and expand-contract sequencing for wide refactors.
- A tight feedback-loop gate for debugging: one red-capable command already observed failing before hypotheses, minimise repro, ranked falsifiable hypotheses, one-variable instrumentation, correct regression seam and cleanup.
- TDD seams and anti-patterns (implementation-coupled, tautological, mock drift, horizontal slicing), with mocking only at system boundaries.
- Two-axis code review: Standards (repo standards + Fowler smell baseline) and Spec (originating requirements) reviewed by parallel fresh-context subagents and reported side by side.
- Deep-module design vocabulary (module, interface, depth, seam, adapter, leverage, locality), deletion test, design-it-twice and deepening surveys.
- Throwaway prototypes as answer-a-question code (single shareable HTML logic demo or switchable UI variants).
- Agent-document levers: context pointers, context/vs cognitive load, information hierarchy, completion criteria, leading words, positive framing and pruning.
- Dated handoffs, PR body shape (visual summary + before/after evidence + merge danger), and environment retrospectives that turn mechanical mistakes into checks and judgement calls into standards.

## Decision

1. **Enrich existing canonical skills in place** instead of duplicating popular skill names: `brainstorming` (grilling/design tree), `domain-modeling` (glossary/ADR bar), `spec-driven-development` (user stories/seams/testing decisions), `writing-plans` and `incremental-implementation`/`executing-plans` (tracer bullets, blocking edges/frontier, expand-contract), `subagent-driven-development` (fresh context/context pointers), `systematic-debugging` (tight red-capable loop/hypotheses/instrumentation/regression seam/cleanup), `test-driven-development` (pre-agreed seams/anti-patterns/mocking boundaries), `requesting-code-review` (two-axis review + smell baseline), `code-simplification` (deepening survey/deletion test), `research` (background primary-source report), `handoff`, `finishing-a-development-branch` (PR shape), `lesson-review` (retro environment candidates), `writing-skills` and `context-engineering` (writing-for-agents levers/phase boundaries), and `skill-router`/`skill-guide` alias map.
2. **Add two focused model-invoked skills**: `codebase-design` (deep-module vocabulary, deepening survey, design-it-twice) and `prototype` (logic HTML demo vs switchable UI variants, throwaway rules, primary-source capture). Extend profiles `standard`, `full`, `product-delivery`, `frontend` and `backend-security` accordingly.
3. **Keep AgentsKit's own protocol and constraints**: no new runtime dependencies, no copied scripts, no issue-tracker/triage/wayfinder/wizard/teach/software-factory/plugin implementation (those need tracker/harness integrations or broader scope outside the generic kit). Record inspiration in `packs/NOTICE.md`; no upstream files are bundled verbatim.
4. **Update self-host and verification**: add the two skills to `.agents/targets.json`/ledger, catalog/index/profiles, bilingual docs, memory and tests. Add marker tests enforcing the ported disciplines. Counts become 48 skills, 27 roles, 10 teams, 102 declared packs / 190 materialized files.

## Consequences

- The core preset now carries Matt Pocock's strongest process levers (grilling, tight debug loops, two-axis review, deep modules, prototypes, writing-for-agents) while keeping existing skill names and one source of truth per meaning.
- Skill descriptions grow modestly (still under the description budget) and two new model-invoked skills add small always-loaded context cost; mitigation is concise descriptions and progressive disclosure inside each skill.
- No network/CLI behavior changes; consumers get the improvements via normal `packs install`/refresh. External tracker-centric workflows remain out of scope and can be added as project/optional skills.
