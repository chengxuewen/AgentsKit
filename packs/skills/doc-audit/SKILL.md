---
name: doc-audit
description: "Use when asked to audit documentation, decisions or project memory for consistency, stale claims, gaps or phase accuracy, or before a major phase transition. Produces evidence-backed findings across decisions, architecture docs, contracts and agent governance files."
---

# Doc and Architecture Audit

An audit is debt collection, not fault-finding. Check whether docs still match reality and each other.

## Dimensions

1. **Decision liveness**: are accepted decisions reflected in architecture/docs/status? Any superseded or stale claims?
2. **Cross-document consistency**: README/PROTOCOL/MANUAL/docs/contracts/AGENTS mirrors agree on commands, config, boundaries and status.
3. **Agent system**: `.agents/` rules, skills, roles, teams, memory and targets are consistent, linked and have valid frontmatter; pack declarations match existing assets.
4. **Gap coverage**: unresolved decisions, TODOs, missing mirrors/translations, missing verification commands or undocumented behavior.
5. **Phase/status accuracy**: status/backlog claims match actual code/tests; placeholders are clearly labeled.
6. **Links and discoverability**: relative links resolve; new docs are indexed; English/zh-CN mirrors stay aligned.

## Process

1. Clarify scope (full repo, docs folder, specific ADRs) and whether the audit is read-only.
2. Inventory files and run read-only checks (link checker, status/check commands, test suite if read-only safe).
3. Read key sources; collect evidence (file:line, command output) for each finding; separate facts from inference.
4. Report findings with severity, location, impact, recommendation and whether blocking. Ask before fixing unless fixes were requested.
5. Re-run checks after fixes; update CHANGELOG/mirrors when behavior/contracts change.

## Rules

- Do not rewrite docs to match a buggy implementation without noting the conflict; flag which side should change.
- Keep findings concise and deduplicated; cite exact paths/lines.
- Respect existing language/terminology rules and avoid inventing features.
