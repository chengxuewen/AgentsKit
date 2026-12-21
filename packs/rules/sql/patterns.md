---
paths:
  - "**/*.sql"
---
# SQL Patterns

> This file extends [common/patterns.md](../common/patterns.md) with SQL-specific content.

## Migrations and Schema Evolution

- Prefer expand-contract: additive columns/tables/indexes first, backfill in batches, switch reads, verify, then drop old structures.
- Keep migrations idempotent where supported (`IF NOT EXISTS` etc.) and backward-compatible during rolling deploys.
- Create indexes concurrently/online where supported to avoid blocking writes; justify each index with query evidence.

## Queries

- Use parameterized queries/views/functions for repeated logic; avoid duplicated business rules across app and SQL.
- Use keyset pagination for large result sets instead of OFFSET; bound queries with `LIMIT`/filters.
- Use transactions for multi-statement invariants; understand isolation levels and lock ordering.
- Prefer upsert/merge with explicit conflict handling; make background jobs idempotent.

## Inventory View (Example)

```sql
SELECT i.id, i.sku, i.quantity, s.name AS supplier_name
FROM inventory_items AS i
JOIN suppliers AS s ON s.id = i.supplier_id
WHERE s.active = TRUE
ORDER BY i.sku
LIMIT 100;
```

Keep SQL readable and tested with representative data; document complex queries and index rationale.
