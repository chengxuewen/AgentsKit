# Skill Guide

Use this routing table when choosing a built-in skill. Confirm with `skill-router` for ambiguous or multi-skill requests.

| Situation | Primary skill(s) |
|---|---|
| Start any task / check relevant skills | `using-skills` |
| New feature, behavior change or creative design | `brainstorming` -> `spec-driven-development` -> `writing-plans` |
| Ambiguous terminology / domain rules | `domain-modeling` |
| High-stakes or hard-to-reverse decision | `doubt-driven-development` + `think-before-act` |
| Multi-step approved plan | `executing-plans` or `subagent-driven-development` |
| Independent parallel investigations | `dispatching-parallel-agents` |
| Implement or fix behavior test-first | `test-driven-development` |
| Any bug, test failure or unexpected behavior | `systematic-debugging` |
| About to claim done / finish a branch | `verification-before-completion`, `finishing-a-development-branch` |
| Request or receive review | `requesting-code-review`, `receiving-code-review` |
| Isolated worktree / branch setup | `using-git-worktrees` |
| Non-trivial or risky decision | `think-before-act` |
| Multi-module/multi-layer change | `incremental-implementation` |
| Reduce complexity / dead code | `code-simplification` |
| API/protocol contract change | `api-interface-design` |
| External docs/APIs/dependencies | `source-driven-development` |
| Security review or hardening | `security-hardening` |
| Performance/latency/benchmark | `performance-optimization` |
| Browser/UI verification | `browser-testing` |
| Frontend visual direction / accessibility | `frontend-design`, `accessibility-engineering` |
| CI/CD pipeline or gates | `ci-cd-automation` |
| Logs/metrics/traces/alerts | `observability-and-instrumentation` |
| ADR/API/reference docs | `documentation-and-adrs` |
| Remove/replace API, dependency or data model | `deprecation-and-migration` |
| Production release/launch | `shipping-and-launch` |
| Build or integrate MCP servers | `mcp-server-builder` |
| Session handoff / failure postmortem | `handoff`, `session-diagnosis` |
| Technical/product research | `research` |
| Tests generation/coverage | `test-harness` |
| Docs/decision consistency audit | `doc-audit`, `repo-audit` |
| Audit `.agents/` and community skills | `ecosystem-scan` |
| Capture lessons after a session | `lesson-review` |
| Create/edit a skill | `writing-skills` |
| Maintain `.agents/` governance | `self-governance` |

Rules tell you **what** standards apply; skills tell you **how** to execute a workflow. Load only skills relevant to the current task, announce which skill you are using and follow it.
