---
paths:
  - "**/*.sql"
---
# SQL Testing

> This file extends [common/testing.md](../common/testing.md) with SQL-specific content.

## What to Test

- Run migrations up/down (or restore from backup) on a disposable database with production-like shape.
- Seed fixtures and assert constraints, row counts, referential integrity, NULLs, uniqueness and expected query results.
- Test queries with `EXPLAIN`/query plans for hot paths; check indexes are used and avoid unbounded scans.
- Wrap tests in transactions/rollback where possible; isolate schemas/databases per test run.

## Verification

```bash
psql "$TEST_DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/up.sql
psql "$TEST_DATABASE_URL" -c "EXPLAIN ANALYZE SELECT ..."
```

Never test destructive migrations against shared/production databases. Record database version and extension assumptions.
