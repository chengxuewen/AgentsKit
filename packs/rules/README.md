# Rules Packs

Built-in rule presets for consumer repositories. Rules define standards and checklists; skills in `.agents/skills/` provide step-by-step workflows for applying them. In this repository `.agents/rules/` is the single authoring source for built-in rule content (and local project rules such as `.agents/rules/agentskit/`); release builds assemble logical `packs/rules/` assets for distribution.

## Layout

```text
.agents/rules/
  common/        language-agnostic baseline (always recommended)
  c/             C specific rules (extends common)
  cpp/           C++ specific rules (extends common)
  csharp/        C# specific rules (extends common)
  dart/          Dart/Flutter specific rules (extends common)
  golang/        Go specific rules (extends common)
  java/          Java specific rules (extends common)
  kotlin/        Kotlin specific rules (extends common)
  perl/          Perl specific rules (extends common)
  php/           PHP specific rules (extends common)
  python/        Python specific rules (extends common)
  rust/          Rust specific rules (extends common)
  shell/         Shell/Bash specific rules (extends common)
  sql/           SQL/database specific rules (extends common)
  swift/         Swift specific rules (extends common)
  typescript/    TypeScript/JavaScript specific rules (extends common)
  web/           Web/frontend specific rules (extends common)
  agentskit/     AgentsKit-repository project-specific rules (not a built-in pack)
```

Each language/domain pack contains `coding-style.md`, `testing.md`, `patterns.md`, `security.md` and `hooks.md`; `web/` additionally contains `design-quality.md`, `performance.md` and `accessibility.md`. There are 16 language/domain packs and 22 common rules (105 rule files total). Language rule files carry `paths:` frontmatter globs and start by referencing their common counterpart, so hosts that support rule auto-attachment can load only the relevant files.

## Common Rules

| File | Purpose |
|---|---|
| [coding-style.md](../../.agents/rules/common/coding-style.md) | Language-agnostic style, error handling, validation and code quality checklist |
| [constraints.md](../../.agents/rules/common/constraints.md) | Always-on safety and verification constraints |
| [security.md](../../.agents/rules/common/security.md) | Secrets, trust boundaries, access control, dependencies and response |
| [testing.md](../../.agents/rules/common/testing.md) | TDD, test layers, AAA, failure handling and verification commands |
| [code-review.md](../../.agents/rules/common/code-review.md) | Review triggers, checklist, severity levels and workflow |
| [development-workflow.md](../../.agents/rules/common/development-workflow.md) | Research, plan, confirmation gate, incremental implementation and review |
| [edit-safety.md](../../.agents/rules/common/edit-safety.md) | Safe editing, immediate verification and shell hygiene |
| [git-workflow.md](../../.agents/rules/common/git-workflow.md) | Commits, branches/worktrees, PRs and recovery |
| [hooks.md](../../.agents/rules/common/hooks.md) | Hook types and design rules |
| [lesson-memory.md](../../.agents/rules/common/lesson-memory.md) | Capturing lessons into `.agents/memorys/` |
| [patterns.md](../../.agents/rules/common/patterns.md) | Reusable architecture and reliability patterns |
| [performance.md](../../.agents/rules/common/performance.md) | Measure-first performance and agent context budgets |
| [agents.md](../../.agents/rules/common/agents.md) | Delegation, parallelism, confirmation and memory updates |
| [decision-gates.md](../../.agents/rules/common/decision-gates.md) | When to stop and ask before acting |
| [skill-guide.md](../../.agents/rules/common/skill-guide.md) | Routing table from situations to built-in skills |
| [communication.md](../../.agents/rules/common/communication.md) | Status updates, asking questions, reporting problems and handoffs |
| [tool-routing.md](../../.agents/rules/common/tool-routing.md) | Choosing dedicated tools vs shell, parallel calls and safe commands |
| [platform-compatibility.md](../../.agents/rules/common/platform-compatibility.md) | Cross-platform paths, shells, wrappers and tests |
| [containers.md](../../.agents/rules/common/containers.md) | Dockerfile/compose reproducibility, security and verification |
| [observability.md](../../.agents/rules/common/observability.md) | Logs, metrics, traces, alerts, redaction and verification |
| [accessibility.md](../../.agents/rules/common/accessibility.md) | WCAG 2.2 AA checklist, keyboard/focus, ARIA and verification |
| [database-migrations.md](../../.agents/rules/common/database-migrations.md) | Expand-contract, backups, idempotency, rollback and validation |

## Layering and Precedence

1. `common/` defines universal defaults.
2. Language/domain packs extend `common/` and take precedence where idioms differ (specific overrides general).
3. Project rules under `.agents/rules/` may add stricter project-specific constraints; they must not weaken security or safety constraints.
4. Every rule should be actionable: include a concrete check or command and a clear pass/fail or blocking condition where possible.

Projects select rule packs in `.agents/targets.json` (`"packs": ["rules/common", "rules/rust", ...]`). `init --languages rust,shell` appends `rules/<lang>` entries to that list. `packs install --declared` materializes selected pack content into `.agents/`; pack content is resolved from `.agents/` in this authoring checkout and from assembled embedded `packs/` assets in release builds.
