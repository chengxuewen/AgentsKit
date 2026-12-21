---
name: repo-audit
description: "Use for a read-only whole-repository audit of structure, tests, configs, generated layers, documentation and agent governance. Produces concise evidence-backed findings with severity and impact."
---

# Repo Audit

A read-only workflow for taking stock of a repository and producing evidence-backed conclusions.

1. Clarify scope and constraints: read-only vs writable, target directories, time range, focus areas.
2. Inventory: structure, manifests, entrypoints, configs, generated layers, tests, uncommitted changes (`git status`, `git log -1`, project status/check commands if available).
3. Inspect quality signals: test coverage/commands, lint/CI config, dependency pins, secret hygiene, docs/mirrors, TODO/placeholder claims.
4. Record evidence per item (file:line or exact command output); separate facts from speculation.
5. Output a short finding list: problem, impact, recommendation, severity/blocking or not, owner/next step.
6. Do not modify files during the audit; wait for explicit confirmation before fixing.

Combine with `doc-audit` for documentation consistency, `security-hardening` for security depth and `ecosystem-scan` for agent-system/preset review.
