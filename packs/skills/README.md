# Skills Packs

Built-in skill presets (46 core skills). Each skill lives in `.agents/skills/<name>/SKILL.md` (single authoring source in this repository; release builds assemble logical `packs/skills/` assets) with YAML frontmatter (`name`, `description`) and a concise Markdown workflow. Default language is English; projects can add locale-specific skills separately.

## Catalog

| Skill | Category | Purpose |
|---|---|---|
| `using-skills` | Meta | Check and follow applicable skills before acting |
| `brainstorming` | Workflow | Agree on design through context, questions and options |
| `writing-plans` | Workflow | Turn approved design into bite-sized verifiable tasks |
| `executing-plans` | Workflow | Execute an approved plan in batches with checkpoints |
| `subagent-driven-development` | Workflow | Fresh subagent per task with spec + quality review |
| `dispatching-parallel-agents` | Workflow | Run independent investigations concurrently |
| `test-driven-development` | Quality | RED-GREEN-REFACTOR discipline |
| `systematic-debugging` | Quality | Root-cause phases before fixes |
| `verification-before-completion` | Quality | Fresh evidence before completion claims |
| `requesting-code-review` | Quality | Prepare review briefs and act on findings |
| `receiving-code-review` | Quality | Verify feedback technically before implementing |
| `using-git-worktrees` | Git | Isolated worktree setup with baseline checks |
| `finishing-a-development-branch` | Git | Verify and choose merge/PR/keep/discard |
| `writing-skills` | Meta | Author and test new skills |
| `think-before-act` | Workflow | Research, options and approval for non-trivial work |
| `skill-router` | Meta | Recommend minimal skill combinations for ambiguous intent |
| `lesson-review` | Governance | Extract session lessons into memory |
| `doc-audit` | Governance | Audit docs/decisions/mirrors for consistency |
| `repo-audit` | Governance | Read-only whole-repository audit |
| `self-governance` | Governance | Maintain `.agents/` governance safely |
| `adjudication-walkthrough` | Governance | Walk owner adjudication one decision at a time with evidence and rulings |
| `memory-curation` | Governance | Curate cold Markdown memory, disposable hot caches and reviewed promotions |
| `ecosystem-scan` | Governance | Audit `.agents/` and screen external skills/rules/roles |
| `code-simplification` | Engineering | Behavior-preserving complexity reduction |
| `incremental-implementation` | Engineering | Thin vertical slices with verification |
| `api-interface-design` | Engineering | Contract-first API/protocol design |
| `browser-testing` | Engineering | Real-browser UI/runtime verification |
| `frontend-design` | Design | Intentional visual direction, tokens and accessibility |
| `ci-cd-automation` | Operations | Reproducible CI gates and pipelines |
| `context-engineering` | Engineering | Route relevant rules/skills/context per task |
| `performance-optimization` | Engineering | Measure, profile, optimize and verify |
| `security-hardening` | Security | Audit secrets, access control, injection, dependencies |
| `source-driven-development` | Engineering | Verify external APIs against official docs |
| `test-harness` | Quality | Generate/run tests across stacks with AAA conventions |
| `spec-driven-development` | Workflow | Write PRD/spec and acceptance criteria before code |
| `domain-modeling` | Workflow | Shared glossary, invariants and deep module boundaries |
| `doubt-driven-development` | Quality | Adversarial fresh-context review for high-stakes decisions |
| `accessibility-engineering` | Design | WCAG 2.2 AA audit and remediation with browser checks |
| `observability-and-instrumentation` | Operations | Structured logs, metrics, traces and actionable alerts |
| `documentation-and-adrs` | Governance | Write ADRs, API/reference docs and keep mirrors consistent |
| `deprecation-and-migration` | Engineering | Compatibility windows, expand-contract, rollback and cleanup |
| `shipping-and-launch` | Operations | Pre-launch checks, staged rollout, monitoring and rollback |
| `mcp-server-builder` | Engineering | Design, secure and test MCP servers/tool integrations |
| `handoff` | Workflow | Concise session/agent handoff with evidence and next steps |
| `session-diagnosis` | Governance | Blameless postmortem of failed or looping sessions |
| `research` | Workflow | Cited primary-source research with facts/inference separated |

## Rules

- Descriptions state what the skill does and when to use it; names match directory names.
- Keep `SKILL.md` focused (under ~500 lines); put deep references in the skill folder and load them on demand.
- Skills are instructions, not permission to bypass constraints/gates/approval. Never include secrets or machine-specific paths.
- `packs/NOTICE.md` records community and workspace inspiration/attribution; see `packs/EVALUATION.md` for offline trigger/quality evaluation guidance.
- Domain/heavy third-party skills belong in `packs/optional/` with provenance/license/security review, not in the default core.
