---
name: Feature request
about: Propose a scoped improvement that fits AgentsKit's constraints
title: "[feature] "
labels: enhancement
---

## Problem / Use Case

What user or repository workflow is blocked or unnecessarily hard today?

## Proposed Change

Describe the smallest useful change and which existing command/module/surface it affects.

## Constraints Check

- [ ] Python 3.8+ standard library only; no daemon/WebUI/memory engine/MCP gateway/lock service
- [ ] Keeps `.agents/` as the single source of truth and `packs/` as thin metadata/templates
- [ ] Considers bilingual docs/help and backward compatibility
- [ ] Works offline/read-only where required (`check`/`status`/`doctor`)

## Alternatives / Evidence

Mention alternatives considered, related ADRs/backlog items, or examples from other repositories/tools.
