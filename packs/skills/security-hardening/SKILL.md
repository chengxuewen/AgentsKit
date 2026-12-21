---
name: security-hardening
description: "Use before releases, after auth/input/network/filesystem/secret handling changes, or when asked for a security audit or vulnerability review. Checks secrets, access control, injection, dependencies and trust boundaries and reports only findings with an attack path."
---

# Security Hardening

## Audit Workflow

1. **Scope and threat model**: target paths/diff/endpoints, assets, attacker capabilities, trust boundaries and constraints. Classify findings with CWE where useful and separate category from severity.
2. **Secrets and config**: scan source/config/workflows/history for credentials, tokens, private keys, hardcoded URLs/ports and `.env` mistakes. Verify untracked local override boundaries.
3. **AuthN/AuthZ**: authentication, session/token expiry, authorization on every protected route/object, tenant/data isolation, CSRF/SSRF/confused-deputy paths, rate limiting.
4. **Input/output**: boundary validation, output encoding/XSS, parameterized SQL, path traversal, archive/file upload limits, command injection, unsafe deserialization.
5. **Supply chain**: dependency advisories/licenses/lockfiles, install scripts, untrusted fetched content, MCP/hook/plugin config permissions.
6. **Filesystem/process/runtime**: least privilege, symlink/path resolution, temp files, subprocess argument arrays, container/network exposure, error leakage.
7. **Verify findings safely**: local fixtures/toy payloads/dry-run/static proof; never run destructive exploits against real services. Downgrade/remove findings without a concrete attack path.

## Remediation

Fix root cause at the right boundary, add a regression check/test, rotate exposed secrets, re-scan similar surfaces and record decisions/pitfalls.

## Report

Verdict (PASS / PASS WITH FINDINGS / BLOCK), scope/commands, findings table (severity, title, location, attack path/impact, fix, verification), rejected candidates and residual risk.
