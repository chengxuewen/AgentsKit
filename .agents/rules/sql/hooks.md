---
paths:
  - "**/*.sql"
---
# SQL Hooks

> This file extends [common/hooks.md](../common/hooks.md) with SQL-specific content.

## Recommended Checks

- **sqlfluff** (or project SQL linter) on changed SQL/migrations.
- Validate migration ordering/syntax in a disposable database; run migration tests and key query checks.
- Review query plans for new indexes/queries on large tables.
- Scan changed SQL for destructive statements and secret/PII logging.

```bash
sqlfluff lint migrations/
# project-specific: apply migrations in a temp database and run migration tests
```
