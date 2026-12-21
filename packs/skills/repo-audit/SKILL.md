---
name: repo-audit
description: Read-only whole-repository audit seed skill; inspect structure, tests, configs and produce evidence-backed findings.
---

# Repo Audit (seed skill)

A read-only workflow for taking stock of a repository and producing evidence-backed conclusions:

1. Clarify audit scope and constraints (read-only/writable, time range, target directories).
2. Inventory structure, configs, test entrypoints and uncommitted changes.
3. Record evidence per item (file path:line or command output); separate facts from speculation.
4. Output a short finding list: problem, impact, recommendation, blocking or not.
5. Do not modify files; wait for owner confirmation before fixing.
