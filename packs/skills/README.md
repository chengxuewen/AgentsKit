# Skills Packs

Built-in skill presets: **58 core skills** — 8 thin workflow entry skills (`tier: workflow`) plus 50 specialist skills (`tier: specialist`, default). Each skill lives in `.agents/skills/<name>/SKILL.md` (single authoring source in this repository; release builds assemble logical `packs/skills/` assets) with YAML frontmatter (`name`, `description`) and a concise Markdown workflow. Workflow entries also declare `tier: workflow` and `requires: [...]`; see [docs/11-workflow-layering.md](../../docs/11-workflow-layering.md) and [ADR-0037](../../docs/adr/0037-layered-workflow-entry-skills.md). Default language is English; projects can add locale-specific skills separately.

## Workflow Entry Skills (8)

These are the small user-facing front door. Each is a thin orchestration contract: it shows a user-visible phase plan, loads required specialist skills only when each phase starts, allows skip/override, and falls back to `skill-router`/`using-skills`. Installing a workflow pack with `agents-kit packs install` automatically installs its required specialist skill packs.

| Entry workflow | Required specialist skills | Purpose |
|---|---|---|
| `deliver-feature` | `brainstorming`, `spec-driven-development`, `writing-plans`, `incremental-implementation`, `test-driven-development`, `verification-before-completion`, `shipping-and-launch` | Feature/product change from idea to verified delivery |
| `review-change` | `requesting-code-review`, `receiving-code-review`, `code-simplification`, `verification-before-completion` | Review a diff/branch before merge |
| `debug-fix` | `systematic-debugging`, `test-driven-development`, `verification-before-completion` | Diagnose and fix a bug/test failure/regression |
| `refactor-architecture` | `codebase-design`, `code-simplification`, `incremental-implementation`, `verification-before-completion` | Simplify code or reshape module boundaries |
| `ui-delivery` | `frontend-design`, `accessibility-engineering`, `browser-testing`, `verification-before-completion`, `shipping-and-launch` | Build/polish UI with accessible browser evidence |
| `security-release` | `security-hardening`, `verification-before-completion`, `shipping-and-launch` | Security review or release readiness |
| `research-decide` | `research`, `brainstorming`, `domain-modeling`, `documentation-and-adrs` | Research leading to a decision/design |
| `docs-governance` | `documentation-and-adrs`, `doc-audit`, `repo-audit`, `self-governance` | Docs/ADRs/memory/agent-governance work |

## Specialist Skills (50)

Specialist skills remain directly callable; they hold the detailed procedures used by workflow entries. Omitted `tier` means `specialist`, and specialist skills must not declare `requires`.

| Skill | Category | Purpose |
|---|---|---|
| `using-skills` | Meta | Check and follow applicable skills before acting |
| `brainstorming` | Workflow | Agree on design via grilling design-tree rounds and options |
| `writing-plans` | Workflow | Tracer-bullet slices, blocking edges and verification |
| `executing-plans` | Workflow | Execute an approved plan/task frontier in verified batches |
| `subagent-driven-development` | Workflow | Fresh-context implementers + spec/quality review per task |
| `dispatching-parallel-agents` | Workflow | Run independent investigations concurrently |
| `test-driven-development` | Quality | Pre-agreed seams, red-green slices and anti-pattern checks |
| `systematic-debugging` | Quality | Tight red-capable diagnosis loop before fixes |
| `verification-before-completion` | Quality | Fresh evidence before completion claims |
| `requesting-code-review` | Quality | Two-axis Standards + Spec review via parallel subagents |
| `receiving-code-review` | Quality | Verify feedback technically before implementing |
| `using-git-worktrees` | Git | Isolated worktree setup with baseline checks |
| `finishing-a-development-branch` | Git | Verify, choose integration option and shape PR body |
| `writing-skills` | Meta | Agent-doc levers: pointers, hierarchy, leading words, pruning |
| `think-before-act` | Workflow | Research, options and approval for non-trivial work |
| `skill-router` | Meta | Recommend skill combinations and workflow aliases |
| `lesson-review` | Governance | Extract lessons and retro environment improvements |
| `doc-audit` | Governance | Audit docs/decisions/mirrors for consistency |
| `repo-audit` | Governance | Read-only whole-repository audit |
| `self-governance` | Governance | Maintain `.agents/` governance safely |
| `adjudication-walkthrough` | Governance | One-at-a-time owner adjudication protocol: seven-part plain-text template, seven-part lens, queue/landing/closure discipline |
| `decision-lenses` | Governance | Default-on community-practice, long-term and most-reasonable-option lenses for any option set |
| `expert-panel-review` | Quality | Bounded multi-role review with isolated lenses and preserved disagreement |
| `memory-curation` | Governance | Curate cold Markdown memory, disposable hot caches and reviewed promotions |
| `ecosystem-scan` | Governance | Audit `.agents/` and screen external skills/rules/roles |
| `code-simplification` | Engineering | Behavior-preserving simplification and deepening surveys |
| `codebase-design` | Engineering | Deep-module vocabulary, deepening survey and design-it-twice |
| `prototype` | Engineering | Throwaway logic HTML demo or switchable UI variants |
| `incremental-implementation` | Engineering | Thin vertical slices with immediate verification |
| `api-interface-design` | Engineering | Contract-first API/module boundaries, data models and compatibility |
| `browser-testing` | Engineering | Browser/DevTools clicks, console/network logs and failure evidence |
| `frontend-design` | Design | Anti-template UI: explore/define/deliver, component systems and screenshot-only visual review |
| `ci-cd-automation` | Operations | Reproducible CI gates and pipelines |
| `context-engineering` | Engineering | Minimal context routing + phase-boundary hygiene |
| `performance-optimization` | Engineering | Measure, profile, optimize and verify |
| `security-hardening` | Security | Audit secrets, access control, injection, dependencies |
| `source-driven-development` | Engineering | Verify external APIs against official docs |
| `test-harness` | Quality | Generate/run tests across stacks with AAA conventions |
| `spec-driven-development` | Workflow | Idea -> requirements/design/tasks with user stories and test seams |
| `domain-modeling` | Workflow | Shared glossary, invariants, ADR bar and deep module boundaries |
| `doubt-driven-development` | Quality | Adversarial fresh-context review for high-stakes decisions |
| `accessibility-engineering` | Design | WCAG 2.2 AA audit and remediation with browser checks |
| `observability-and-instrumentation` | Operations | Structured logs, metrics, traces and actionable alerts |
| `documentation-and-adrs` | Governance | Write ADRs, API/reference docs and keep mirrors consistent |
| `deprecation-and-migration` | Engineering | Compatibility windows, expand-contract, rollback and cleanup |
| `shipping-and-launch` | Operations | Env/build/rollback preflight, staged rollout and post-launch checks |
| `mcp-server-builder` | Engineering | Design, secure and test MCP servers/tool integrations |
| `handoff` | Workflow | Dated portable handoff with pointers and suggested skills |
| `session-diagnosis` | Governance | Blameless postmortem of failed or looping sessions |
| `research` | Workflow | Cited primary-source report with facts/inference/gaps separated |

The six-phase solo product delivery path is available through the `deliver-feature` workflow entry or the specialist sequence `spec-driven-development` -> `api-interface-design` -> `frontend-design` -> `incremental-implementation` -> `browser-testing` -> `shipping-and-launch`. Common workflow aliases map to canonical names: `api-and-interface-design` -> `api-interface-design`, `frontend-ui-engineering` -> `frontend-design`, `browser-testing-with-devtools` -> `browser-testing`. `frontend-design` runs an anti-AI-template explore/define/deliver loop with independent screenshot-only `design-reviewer` scoring and human-owned taste/direction.

## Rules

- Descriptions state what the skill does and when to use it; names match directory names.
- Keep `SKILL.md` focused (under ~500 lines); put deep references in the skill folder and load them on demand.
- Workflow entry skills are thin orchestration entries (`tier: workflow`, `requires` specialist skills only, max two layers); specialist skills default to `tier: specialist` and must not declare `requires`.
- Skills are instructions, not permission to bypass constraints/gates/approval. Never include secrets or machine-specific paths.
- `packs/NOTICE.md` records community and workspace inspiration/attribution; see `packs/EVALUATION.md` for offline trigger/quality evaluation guidance.
- Domain/heavy third-party skills belong in `packs/optional/` with provenance/license/security review, not in the default core.
