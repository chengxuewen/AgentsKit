---
name: repo-audit
description: Read-only whole-repository audit skill; inspect structure, tests, configs and produce evidence-backed findings.
---

# Repo Audit

A read-only workflow for taking stock of AgentsKit or a consumer repository and producing evidence-backed conclusions:

1. Clarify audit scope and constraints (read-only vs writable, target directories, time range).
2. Inventory structure, configs, generated layer, tests and uncommitted changes (`git status`, `python3 -m agents_kit --repo . status --json`, `check --json`, `mcp status --json`).
3. Record evidence per item (file path:line or command output); separate facts from speculation.
4. Output a short finding list: problem, impact, recommendation, blocking or not.
5. Do not modify files during an audit; wait for owner confirmation before fixing.
