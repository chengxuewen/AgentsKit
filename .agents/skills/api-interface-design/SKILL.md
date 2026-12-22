---
name: api-interface-design
description: "Use before adding or changing public APIs, module traits/interfaces, RPC or WebSocket message types or REST endpoints. Defines the contract first, checks backward compatibility and specifies contract tests before implementation."
---

# API Interface Design

Define the contract before implementation; code is decoration around boundaries.

## Identify the Boundary

- Internal module trait/interface (signature stability, ownership/lifetimes, error types)
- RPC/WebSocket message protocol (tagged unions, field names, additive evolution)
- REST/HTTP API (OpenAPI/JSON Schema, status codes, pagination, error format)
- CLI/config/file format (flags, schema versioning, defaults, migration)

## Write the Contract First

- Keep interfaces small and cohesive; avoid leaking implementation types or exposing internal errors.
- Use explicit typed error models (`Result`/typed exceptions/problem details); reserve error code ranges and document them.
- Use stable wire conventions (for example snake_case JSON tags with an explicit tag field) and keep client/server in sync.
- Add `#[non_exhaustive]`/default implementations/extensible enums where future growth is expected.
- Validate at boundaries with schemas; never trust external payloads.

## Backward Compatibility

| Change | Typical safety |
|---|---|
| Add optional field/variant/method with default | Usually safe; update round-trip/E2E tests |
| Rename/remove field or variant, change type/tag | Breaking; require versioning/deprecation/migration |
| Change semantics/order/timing | Potentially breaking; document and test observable behavior |

Remember Hyrum's Law: observable behavior becomes a de facto contract. For unavoidable breaking changes, version the endpoint/schema, provide a deprecation window and migration guide.

## Verification

- Contract/round-trip tests (serialize/deserialize, schema validation, error cases).
- End-to-end test across client/server or boundary.
- Docs/OpenAPI/spec updated; generated types refreshed from source.

Use with `source-driven-development` for external API/dependency conventions and `test-harness` for contract test skeletons.
