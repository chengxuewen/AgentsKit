# ADR-0016: Self-Governance Non-MCP Surface Transition (Manual + Lightweight Validation)

- Status: Accepted (2026-12-21, user-adjudicated one by one); v0.3 marker rendering implemented via [ADR-0021](0021-post-review-hardening.md)
- Related: [docs/adr/0006-commit-conventions-and-self-governance.md](0006-commit-conventions-and-self-governance.md), [AGENTS.md](../../AGENTS.md), [.agents/memorys/decisions.md](../../.agents/memorys/decisions.md)

## Context

This repository's `.agents/rules`, `.agents/skills`, `.agents/agents`, `.agents/memorys` and the `AGENTS.md`/`AGENTS.zh-CN.md` `agents-skills`/`agents-memory` marker regions are currently maintained manually (labeled as such), because `sync` renders only the MCP layer and `drift/skills/rules/memory/nested` gates are still skeletons. Implementing a full non-MCP renderer immediately would distract from v0.2 P0 hardening and risk a half-designed model; permanently staying manual would contradict the product's single-source/rendering value.

## Decision

Adopt a staged transition:

1. **v0.2**: keep the `AGENTS.md`/`AGENTS.zh-CN.md` marker regions manually maintained and explicitly labeled as transitional; add a minimal self-governance validation/check that verifies skill `SKILL.md` frontmatter (`name`, `description`), memory files exist, AGENTS markers are paired and referenced links resolve, and `.agents/targets.json` pack declarations match actual kit `packs/` (fix `skills/self-governance` mismatch).
2. **v0.3**: after the RenderPlan/Adapter pipeline is unified, implement full deterministic non-MCP rendering (skills index, memory digest, AGENTS marker regions, rules/CONSTRAINTS references) with drift checks; replace the manual transition note.
3. Do not add new manually maintained generated surfaces in the interim; do not remove markers now (they provide useful agent digests and are referenced by templates/protocol).

Implementation and tests are tracked in the hardening/roadmap batches; current manual markers remain until v0.2 validation lands and v0.3 rendering replaces them.

## Consequences

- P0 hardening keeps priority while a light gate prevents broken links/frontmatter/pack mismatches.
- `.agents/` and AGENTS summaries can drift semantically in v0.2 (manual duplicate); docs/memory must state this clearly until v0.3.
- Future non-MCP renderer will reuse the same RenderPlan/drift path as MCP, minimizing rework.
