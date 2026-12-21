---
name: deprecation-and-migration
description: "Use when removing or replacing an API, dependency, data model, configuration or system, or when planning a staged migration. Defines compatibility windows, expand-contract steps, telemetry, rollback and safe cleanup so users and code migrate without surprise breakage."
---

# Deprecation and Migration

Treat old code as a liability, but migrate users and data with an explicit safe path.

## Plan

1. **Inventory**: who/what depends on the old surface (call sites, clients, configs, data, docs, tests). Choose replacement and compatibility contract.
2. **Choose strategy**: compulsory vs advisory deprecation; expand-contract (add new -> dual-read/write or adapter -> migrate -> verify -> remove old), feature flags, versioned endpoints/schemas.
3. **Communicate**: mark deprecated surface in docs/code with owner, reason, replacement and removal date/version; provide migration guide/examples.
4. **Instrument**: measure usage of old path (logs/metrics, no PII) to know when it is safe to remove.
5. **Migrate data safely**: backup/rollback plan, idempotent scripts, validation checks, staged batches, expand-contract for schemas; never run destructive migrations without approval.
6. **Verify**: tests for both old/new paths during transition, contract/compatibility checks, E2E on migrated paths; remove zombie code/flags only after usage is zero or deadlined.

## Guardrails

- Do not silently rename/remove public APIs or change wire formats; version or deprecate explicitly.
- Keep changes small and reversible; record irreversible decisions in ADRs.
- Clean up docs/tests/memory and delete dead compatibility code in a dedicated follow-up once safe.

## Output

Migration plan with dependency inventory, phases, compatibility window, telemetry, rollback, data verification and cleanup checklist.
