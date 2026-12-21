---
paths:
  - "**/*.sql"
---
# SQL Security

> This file extends [common/security.md](../common/security.md) with SQL-specific content.

## Injection and Access

- Always use parameterized queries/prepared statements; never concatenate untrusted input into SQL (including identifiers/ORDER BY—allowlist them).
- Grant least privilege: application roles only needed tables/operations; separate migration/admin roles; avoid superuser for app runtime.
- Enforce row-level/tenant isolation at the database or service boundary; test cross-tenant access denial.
- Do not store plaintext secrets/credentials; hash passwords with a slow KDF; protect backups/encryption keys.
- Treat personal/sensitive data with minimization, retention and audit requirements; redact from logs/errors.

## Guardrails

- Never run destructive statements (`DROP`, `TRUNCATE`, mass `UPDATE/DELETE`) without explicit approval, backups and a rollback plan.
- Disable/limit dangerous features (e.g. `xp_cmdshell`, untrusted extensions, `COPY ... PROGRAM`) unless explicitly justified.
- Review migration SQL and stored procedures for injection, SQL SECURITY DEFINER mistakes and over-broad grants.
