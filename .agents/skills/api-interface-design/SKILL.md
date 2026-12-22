---
name: api-interface-design
description: "Use before adding or changing public APIs, module contracts, data structures, RPC/WebSocket message types or REST endpoints. Maps call boundaries and data models first, defines the contract, checks backward compatibility and specifies contract tests before implementation."
---

# API and Interface Design

Define module boundaries, data shapes and contracts before implementation; avoid mid-project rewrites. Use `codebase-design` for the deep-module/seam/adapter vocabulary.

## Map Boundaries and Data First

- List callers/callees and dependency direction; flag cycles, unclear ownership and cross-layer leakage.
- Identify the boundary kind: internal module trait/interface (signature stability, ownership/lifetimes, error types), RPC/WebSocket message protocol (tagged unions, field names, additive evolution), REST/HTTP API (OpenAPI/JSON Schema, status codes, pagination, error format), or CLI/config/file format (flags, schema versioning, defaults, migration).
- Define data structures/entities, IDs, units, nullability/optionality, invariants, validation limits, serialization format and persistence/migration impact.
- Decide what stays internal and which types are shared; keep interfaces small and cohesive. Split or document shallow/ambiguous modules before writing adapters.
- If the boundary map changes the specification, update `design.md`/requirements before coding and record significant decisions in an ADR.

## Write the Contract First

- Write signatures/types or the schema/OpenAPI/JSON Schema first, including request, response and typed error models (`Result`/typed exceptions/problem details) with reserved error-code ranges.
- Specify timeout, retry/idempotency, auth/permissions, pagination and ordering/consistency behavior where applicable.
- Use stable wire conventions (for example snake_case JSON tags with an explicit tag field) and keep client/server generated types in sync.
- Validate at boundaries with schemas; never trust external payloads or expose internal implementation errors.
- Add extensible defaults/variants/optional fields where future growth is expected, and document migration/versioning for breaking changes.

## Backward Compatibility

| Change | Typical safety |
|---|---|
| Add optional field/variant/method with default | Usually safe; update round-trip/E2E tests |
| Rename/remove field or variant, change type/tag | Breaking; require versioning/deprecation/migration |
| Change semantics/order/timing | Potentially breaking; document and test observable behavior |

Remember Hyrum's Law: observable behavior becomes a de facto contract. For unavoidable breaking changes, version the endpoint/schema, provide a deprecation window and a migration guide.

## Verification

- Contract/round-trip tests (serialize/deserialize, schema validation, validation/error cases).
- Integration/E2E test across client/server or the module boundary.
- Docs/OpenAPI/spec updated; generated types or clients refreshed from source.

Use with `source-driven-development` for external API/dependency conventions, `test-harness` for contract test skeletons and `frontend-design`/`browser-testing` when the contract crosses into UI state.
