# ADR-0037: Layered Workflow Entry Skills

- Status: Accepted (2026-12-22, owner approved the layered hybrid model)
- Related: [ADR-0017](0017-built-in-preset-library.md), [ADR-0018](0018-preset-expansion-phase-two.md), [ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md), [ADR-0032](0032-solo-product-delivery-workflow-presets.md), [docs/11-workflow-layering.md](../11-workflow-layering.md)

## Context

The built-in library grew to 48 specialist skills plus roles, teams, rules and workflow aliases. The knowledge is valuable, but exposing every specialist skill as an equal primary entry creates choice overload, overlapping triggers, a long root `AGENTS.md` skills index and repeated routing metadata. At the same time, merging specialists into a few large skills would create monolithic prompts, broad triggers, unnecessary context loading and harder maintenance/testing.

The owner approved a **small front door, deep library** model: a few scenario workflow entry skills orchestrate existing specialist skills on demand. Auto-invocation must stay explicit, visible and testable rather than depending on hidden recursive skill calls.

## Decision

Adopt two skill layers while preserving all existing specialist skills and aliases:

1. **Workflow entry skills** (`tier: workflow`): eight short, intent-named entries:
   - `deliver-feature`: brainstorming -> spec -> plan -> incremental implementation + TDD -> verify -> release prep
   - `review-change`: two-axis review -> feedback triage -> simplification -> re-verify
   - `debug-fix`: red-capable diagnosis loop -> regression test/fix -> verify
   - `refactor-architecture`: codebase design -> simplification/deepening -> incremental slices -> verify
   - `ui-delivery`: frontend design -> accessibility -> browser evidence -> verify -> release prep
   - `security-release`: security hardening -> verify -> release preflight
   - `research-decide`: cited research -> design-tree questioning -> domain language -> ADR docs
   - `docs-governance`: doc/repo audit -> documentation/ADR updates -> governance maintenance
2. **Specialist skills** (existing 48, default `tier: specialist`): remain independently callable and hold the detailed procedures.
3. **Metadata contract**: workflow frontmatter declares `tier: workflow` and `requires: [canonical-skill-names]`; `packs/index.json` mirrors `tier` and `requires` as pack ids (`skills/<name>`). Workflow skills orchestrate specialists only (max two layers); specialist skills do not declare `requires`. The skills gate validates tiers, references, self-references and layering.
4. **Thin orchestration contract**: each workflow defines a user-visible plan, phase flow, loading contract (load a required specialist only when its phase starts, announce it, allow explicit skip/override), fallback to `skill-router`/`using-skills` and stop/escalate conditions. No specialist content is copied into workflow entries.
5. **Dependency closure and profiles**: `packs install` expands declared workflow `requires` transitively so installing a workflow pack also installs its specialist skill packs; profiles that contain a workflow must contain all required specialist packs (reference closure enforced by tests). All built-in profiles include the eight workflow entries.
6. **Presentation and UX**: the generated root skills index lists workflow entry skills first, followed by specialist skills; `using-skills`, `skill-router`, `skill-guide`, `packs/skills/README.md`, README/MANUAL and CLI help describe the same two-layer model and direct specialist fallback.
7. **Governance**: new capabilities normally extend a specialist skill; add a workflow entry only for a recurring end-to-end intent spanning multiple specialists. Keep the workflow count small and test metadata, dependency closure, catalog consistency and trigger/description uniqueness.

## Consequences

- Skill count becomes 56 (8 workflow entries + 48 specialist skills); roles/teams/rules do not change. Self-host pack declarations grow by 8 workflow packs.
- Users and models get a small named entry surface while retaining the complete specialist library; specialist names and workflow aliases stay compatible.
- Workflow behavior remains deterministic and inspectable because the entry skill explicitly names phase order, required specialists and loading conditions instead of relying on implicit nested calls.
- Profiles and `packs install` guarantee that a selected workflow brings its required specialists, avoiding partially installed workflows.
- Root AGENTS markers, catalog/index, CLI help, docs and tests need to stay synchronized; validation failures surface missing metadata or broken closure early.
- This is an additive MINOR-style protocol extension (optional `tier`/`requires` frontmatter and index `requires` metadata); existing consumer projects without workflow metadata keep default specialist behavior.
