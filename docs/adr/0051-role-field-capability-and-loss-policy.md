# ADR-0051: Role Field Capability Metadata and Loss Policy

- Status: Accepted (2026-12-29; implementation in progress for the PolyOrch upstream-feedback pilot)
- Related: [ADR-0019](0019-packs-install-and-multihost-adapters.md), [ADR-0021](0021-post-review-hardening.md), [ADR-0050](0050-root-document-ownership-and-budget.md)

## Context

Host adapters render role source files (`.agents/agents/*.md`) into host-specific agent configs. OpenCode v2 accepts a fixed frontmatter field set (`name`/`description`/`mode`/`model`/`variant`/`hidden`/`color`/`steps`/`disabled`/`permissions`) and does not carry source `tools`/`skills` fields; other adapters accept `tools`/`skills`/`permission` and drop unknown fields. Dropping fields silently hides the difference between source intent and generated host output. Existing projects must keep byte-identical generated cards by default.

## Decision

1. Expose deterministic per-host role-field capability metadata (`role_field_capabilities(host_kind)`): supported fields plus mapped source fields (for example `read_only` mapped to OpenCode v2 `permissions` or CodeBuddy/Qoder tool filtering plus `permission`).
2. Add optional `role_fields` configuration in `.agents/targets.json`:
   - `policy`: `warn` (default), `preserve`, `strict`, or `off`.
   - `warn`: keep generated output unchanged; emit `ROLE_FIELD_DROPPED` warning findings for non-empty source role fields not represented by the target host.
   - `strict`: same diagnostic as error so `check` fails.
   - `preserve`: keep generated frontmatter unchanged and append a deterministic `Preserved role fields` block to the generated card body containing the dropped source fields/values.
   - `off`: no diagnostic or preservation.
3. Capability metadata and policy apply to all host adapters through the shared `render_agent_card_with_diagnostics` path; diagnostics point at the source role path and name the host kind and dropped fields. Empty values are not reported.
4. No change to generated output under default `warn`/`strict`/`off`; no new command tree or network behavior. Projects whose roles intentionally carry portable metadata can set `off` (the AgentsKit self-host targets do so to keep its zero-finding self-check).

## Consequences

- Default `warn` reports hidden field loss without failing `check`; `strict` lets projects block lossy conversions; `preserve` keeps the information visible on hosts without native fields.
- Upstream self-host targets set `role_fields.policy = "off"` because all built-in roles carry portable `tools`/`skills` metadata; other projects choose their own policy.
- Status `config.role_fields` exposes the parsed policy.
