# Database Migrations (common)

Treat schema and data migrations as reversible, observable production changes.

## Design

- Prefer expand-contract: add new columns/tables/indexes first, dual-write/backfill, switch reads, verify, then remove old structures later.
- Keep migration scripts small, ordered, idempotent where possible, and checked into source control with the application change.
- Use explicit transactions where supported; know lock behavior and avoid long locks/table rewrites on hot tables.
- For destructive changes (drop/rename/type change), require explicit approval, backups/snapshots and a rollback/restore plan.

## Data Safety

- Back up/verify restore before irreversible migrations; test on production-like data volume/shape.
- Validate row counts, constraints, orphan/null/duplicate checks before and after each phase; record evidence.
- Handle application/schema compatibility during rolling deploys (old and new code may run simultaneously).
- Never store credentials in migrations or logs; avoid logging sensitive row values.

## Verification

- [ ] Migration up/down (or rollback) tested on a disposable database
- [ ] Application tests cover old/new schema during transition
- [ ] Performance/lock impact assessed for large tables
- [ ] Monitoring/backfill progress and completion criteria defined
