---
paths:
  - "**/*.sql"
---
# SQL Coding Style

> This file extends [common/coding-style.md](../common/coding-style.md) with SQL-specific content.

## Formatting and Naming

- Pick one keyword case (commonly uppercase) and formatting style; use a formatter (e.g. sqlfluff) consistently.
- Use `snake_case` identifiers; plural table names or project convention consistently; explicit column lists instead of `SELECT *` in application queries.
- Alias tables meaningfully; qualify columns in joins; avoid ambiguous/reserved identifiers.
- Name migrations with ordered timestamps/sequence and a descriptive purpose.

## Correctness

- Use explicit `JOIN` syntax and `ON` clauses; avoid accidental cross joins.
- Store timestamps with timezone/UTC convention; avoid implicit timezone conversions.
- Be explicit about NULL semantics (`IS NULL`, `COALESCE`, `NOT IN` with NULLs); define defaults/constraints.
- Use foreign keys/unique/check constraints where the engine supports them; keep transaction boundaries clear.
