# ADR-0033: Anti-AI-Template Visual Design Workflow

- Status: Accepted (2026-12-22, owner-requested preset refinement; extends ADR-0032)
- Related: [ADR-0018](0018-preset-expansion-phase-two.md), [ADR-0032](0032-solo-product-delivery-workflow-presets.md), [docs/09-preset-landscape.md](../09-preset-landscape.md), [packs/README.md](../../packs/README.md)

## Context

An owner-provided analysis of Anshu Chimala's article on turning AI into a world-class designer (discussed by oil欧呦) highlights why raw prompts produce homogenized "AI-looking" UI: token prediction favors common, safe defaults (purple gradients, generic centered heroes, uniform card grids, stock icons and safe layouts), while distinctive design requires divergent exploration, emotional resonance and human taste. Generic prompt improvements are insufficient; the work needs a guided process inspired by the double-diamond model:

1. **Explore**: diverge beyond generic templates with references/moodboards and genuinely different style territories.
2. **Define**: run an independent review subagent that sees only screenshots, scores the design and drives iterations.
3. **Deliver**: subtract redundant elements, add purposeful imagery/imagery motion to remove AI-generated tells; the human owns direction and aesthetic choices while AI explores and implements.

The repository already had `frontend-design`, `rules/web/design-quality.md`, `ui-design-team`, `design-lead`, `frontend-engineer` and `browser-testing`, but no explicit divergent/review/scoring loop or screenshot-only independent reviewer role.

## Decision

1. **Make the three-stage loop explicit in `frontend-design`**: Explore (3 distinct style territories, references, explicit style constraints/anti-patterns, human selects direction/taste), Define (tokens/components/layout, real screenshots, independent screenshot-only scoring rubric 1-5 with pass threshold average >= 4 and no dimension <= 2, max three rounds/stagnation stop), Deliver (subtract redundant elements, add only purposeful imagery/3D/texture/motion, remove known AI-template tells, verify browser/a11y/performance with before/after evidence).
2. **Strengthen `rules/web/design-quality.md`** with AI-default bias examples, the same Explore/Define/Deliver loop and checklist items for human direction approval, screenshot-only review scoring, subtraction and purposeful media/motion.
3. **Add the read-only `design-reviewer` role** (subagent, tools `read`/`grep`/`glob`): reviews only the product brief + rendered screenshots, never implementation code; returns a scorecard, PASS/ITERATE verdict, top three concrete fixes and what to preserve; stops/escalates on missing screenshots or stagnation. Add it to `ui-design-team` and the `frontend`/`standard`/`full` profiles.
4. **Keep human authority explicit**: the human/design lead owns brand direction and final taste; AI proposes options and implements quickly. `design-lead`/`frontend-engineer`/`ui-design-team` document the explore/define/deliver phases, screenshot loop, subtractive polish and AI-tell removal; `browser-testing` captures stable design screenshot evidence for review.
5. **Validate and synchronize**: tests enforce the role's read-only/screenshot-only contract, team composition, skill markers and profile closure; `packs/index.json`, agents/teams/skills catalog docs, EN/zh docs, ADR indexes, memory and CHANGELOG are updated. Core skills/teams stay 46/10; roles grow from 26 to 27 (28 OpenCode role cards including local `maintainer`); self-host ledger becomes 100 declared packs / 188 files.

## Consequences

- The project now encodes a reproducible anti-homogenization loop rather than relying on generic "make it beautiful" prompts; design improvements become scoreable and iterative.
- A fresh `design-reviewer` subagent evaluates screenshots without implementation bias, while human taste remains the final authority.
- Adds one read-only role and one review loop to UI work (time/quality trade-off), without adding runtime dependencies, model changes or breaking existing skill names.
- Existing frontend consumers get the new role/team behavior through profile installation/refresh; current self-host counts and docs are updated accordingly.
