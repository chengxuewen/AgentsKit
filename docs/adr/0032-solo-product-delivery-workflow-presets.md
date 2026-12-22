# ADR-0032: Solo Product-Delivery Workflow Presets

- Status: Accepted (2026-12-22, owner-requested preset refinement; extends ADR-0018 profile selection; frontend loop extended by ADR-0033)
- Related: [ADR-0017](0017-built-in-preset-library.md), [ADR-0018](0018-preset-expansion-phase-two.md), [ADR-0029](0029-single-source-preset-authoring-under-dot-agents.md), [docs/09-preset-landscape.md](../09-preset-landscape.md), [PROTOCOL.md](../../PROTOCOL.md)

## Context

A single developer needs a coherent flow from an idea to production: requirements/spec -> API and interface boundaries -> frontend UI engineering -> incremental implementation -> browser/DevTools testing -> shipping and launch. The built-in core already contained equivalent skills (`spec-driven-development`, `api-interface-design`, `frontend-design`, `incremental-implementation`, `browser-testing`, `shipping-and-launch`), but their content varied in depth, common workflow aliases (`api-and-interface-design`, `frontend-ui-engineering`, `browser-testing-with-devtools`) did not map clearly, and there was no explicit six-phase route or focused single-developer profile.

## Decision

1. **Keep canonical skill names** to avoid breaking pack ids, profiles, `kit.lock` ledgers and installed consumer projects. Document aliases to canonical names in `skill-router`, `rules/common/skill-guide.md` and catalog docs rather than adding overlapping duplicate skills.
2. **Strengthen the six existing skills**:
   - `spec-driven-development`: turn an idea into `requirements.md`, `design.md` and an ordered `tasks.md` with requirement/task traceability and acceptance criteria.
   - `api-interface-design`: map callers/callees, module/data boundaries, invariants and contracts before implementation; check compatibility and contract tests.
   - `frontend-design`: frontend UI engineering with reusable component systems/design systems, tokens, layout, states and real-browser verification instead of fixed templates.
   - `incremental-implementation`: thin vertical slices with immediate verification and stop-on-failure behavior.
   - `browser-testing`: real-browser/DevTools flow with clicks/input, console/network inspection and failure logs/screenshots/traces for pre-release verification.
   - `shipping-and-launch`: release preflight for environment variables, reproducible build, rollback plan/owner/trigger and post-launch evidence.
3. **Expose the pipeline explicitly**: `skill-router` and `rules/common/skill-guide.md` route the six phases; `feature-delivery-team` includes all six skills and may be followed by a solo developer without spinning up every role.
4. **Add the `product-delivery` profile** (`packs/profiles/product-delivery.json`) bundling `rules/common`, `rules/web`, the six pipeline skills, supporting quality/safety skills and memory templates. Keep existing profiles reference-closed by adding the newly referenced skills to `minimal`/`backend-security` where they include `feature-delivery-team`.
5. **Validate and document**: `tests/test_presets.py` enforces profile inclusion, team composition, alias mapping and concrete skill markers; catalog/index summaries, EN/zh docs and memory notes are updated. Build-in core counts stay unchanged (46 skills, 26 roles, 10 teams).

## Consequences

- Single developers get an explicit installable bundle and discoverable phase order without breaking existing skill ids or duplicating overlapping skills.
- The team and solo paths share one skill sequence; hosts remain declarative and unchanged.
- The profile list grows from five to six; consumers using explicit profile names are unaffected.
