# Skill Guide

Use the workflow entry table first; fall back to the specialist table when no entry fits or the user names a specific skill. Confirm with `skill-router` for ambiguous requests.

## Workflow Entry Skills

| Situation | Entry workflow |
|---|---|
| Deliver a feature/product change end to end | `deliver-feature` |
| Review a diff, branch or change before merge | `review-change` |
| Diagnose and fix a bug/test failure/regression | `debug-fix` |
| Simplify code or reshape module boundaries | `refactor-architecture` |
| Build/polish a UI with browser/accessibility evidence | `ui-delivery` |
| Security review or release readiness | `security-release` |
| Research leading to a decision/design | `research-decide` |
| Docs/ADRs/memory/agent-governance work | `docs-governance` |

Workflow entries are thin orchestration skills with `tier: workflow` and `requires` specialist skills; they load specialists only as phases start. Direct specialist calls remain valid.

## Specialist Skills

| Situation | Primary skill(s) |
|---|---|
| Start any task / check relevant skills | `using-skills` |
| Full project / solo product delivery | `deliver-feature` (or specialist path `brainstorming` -> `spec-driven-development` -> `api-interface-design` -> `codebase-design` -> `prototype` (optional) -> `frontend-design` -> `incremental-implementation` -> `browser-testing` -> `requesting-code-review` -> `shipping-and-launch`) |
| New feature, behavior change or creative design | `brainstorming` (grilling design tree) -> `spec-driven-development` -> `writing-plans` |
| Ambiguous terminology / domain rules / glossary | `domain-modeling` |
| High-stakes or hard-to-reverse decision | `doubt-driven-development` + `think-before-act` |
| Multi-step approved plan / task graph | `executing-plans` or `subagent-driven-development` |
| Independent parallel investigations | `dispatching-parallel-agents` |
| Implement or fix behavior test-first | `test-driven-development` |
| Any bug, test failure or unexpected behavior | `systematic-debugging` |
| About to claim done / finish a branch | `verification-before-completion`, `finishing-a-development-branch` |
| Request or receive review | `requesting-code-review` (Standards + Spec two-axis), `receiving-code-review` |
| PR body / finish branch | `finishing-a-development-branch` |
| Isolated worktree / branch setup | `using-git-worktrees` |
| Non-trivial or risky decision | `think-before-act` |
| Multi-module/multi-layer change | `incremental-implementation` |
| Module interface/shape/deepening survey | `codebase-design` + `code-simplification` |
| Runnable design question / UI variants | `prototype` |
| Reduce complexity / dead code | `code-simplification` |
| API/protocol/module contract change | `api-interface-design` (+ `codebase-design`) |
| External docs/APIs/dependencies | `source-driven-development` |
| Security review or hardening | `security-hardening` |
| Performance/latency/benchmark | `performance-optimization` |
| Browser/UI verification (DevTools, console/network evidence) | `browser-testing` |
| Bug/perf diagnosis loop | `systematic-debugging` (red-capable loop before hypothesis) |
| Frontend UI engineering / visual direction / accessibility | `frontend-design`, `accessibility-engineering` |
| CI/CD pipeline or gates | `ci-cd-automation` |
| Logs/metrics/traces/alerts | `observability-and-instrumentation` |
| ADR/API/reference docs | `documentation-and-adrs` |
| Remove/replace API, dependency or data model | `deprecation-and-migration` |
| Production release/launch | `shipping-and-launch` |
| Build or integrate MCP servers | `mcp-server-builder` |
| Session handoff / phase boundary | `handoff`, `context-engineering` |
| Retro / environment improvements / failure postmortem | `lesson-review`, `session-diagnosis` |
| Technical/product research | `research` |
| Tests generation/coverage | `test-harness` |
| Docs/decision consistency audit | `doc-audit`, `repo-audit` |
| Audit `.agents/` and community skills | `ecosystem-scan` |
| Capture lessons after a session | `lesson-review` |
| Create/edit skill, AGENTS line or agent doc | `writing-skills`, `context-engineering` |
| Maintain `.agents/` governance | `self-governance` |

Workflow entry aliases: `feature`/`deliver` -> `deliver-feature`, `code-review`/`review` -> `review-change`, `bug`/`fix` -> `debug-fix`, `refactor`/`architecture` -> `refactor-architecture`, `ui`/`frontend` -> `ui-delivery`, `release`/`security` -> `security-release`, `research`/`decide` -> `research-decide`, `docs`/`governance` -> `docs-governance`.

Specialist aliases map to canonical skills: `api-and-interface-design` -> `api-interface-design`, `frontend-ui-engineering` -> `frontend-design`, `browser-testing-with-devtools` -> `browser-testing`, `grill-me`/`grill-with-docs`/`grilling` -> `brainstorming` (+ `domain-modeling`), `to-spec` -> `spec-driven-development`, `to-tickets` -> `writing-plans`, `tdd` -> `test-driven-development`, `diagnosing-bugs` -> `systematic-debugging`, `improve-codebase-architecture` -> `codebase-design` + `code-simplification`, `retro` -> `lesson-review`, `pr` -> `finishing-a-development-branch`.

Rules tell you **what** standards apply; skills tell you **how** to execute a workflow. Load only skills relevant to the current task, announce which skill you are using and follow it.
