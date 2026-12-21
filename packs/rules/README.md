# Rules Packs

Built-in rule presets for consumer repositories. Rules define standards and checklists; skills in `packs/skills/` provide step-by-step workflows for applying them.

## Layout

```text
packs/rules/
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
```

Each language/domain pack contains `coding-style.md`, `testing.md`, `patterns.md`, `security.md` and `hooks.md`; `web/` additionally contains `design-quality.md`, `performance.md` and `accessibility.md`. There are 16 language/domain packs and 22 common rules (105 rule files total). Language rule files carry `paths:` frontmatter globs and start by referencing their common counterpart, so hosts that support rule auto-attachment can load only the relevant files.

## Common Rules

| File | Purpose |
|---|---|
| [coding-style.md](common/coding-style.md) | Language-agnostic style, error handling, validation and code quality checklist |
| [constraints.md](common/constraints.md) | Always-on safety and verification constraints |
| [security.md](common/security.md) | Secrets, trust boundaries, access control, dependencies and response |
| [testing.md](common/testing.md) | TDD, test layers, AAA, failure handling and verification commands |
| [code-review.md](common/code-review.md) | Review triggers, checklist, severity levels and workflow |
| [development-workflow.md](common/development-workflow.md) | Research, plan, confirmation gate, incremental implementation and review |
| [edit-safety.md](common/edit-safety.md) | Safe editing, immediate verification and shell hygiene |
| [git-workflow.md](common/git-workflow.md) | Commits, branches/worktrees, PRs and recovery |
| [hooks.md](common/hooks.md) | Hook types and design rules |
| [lesson-memory.md](common/lesson-memory.md) | Capturing lessons into `.agents/memorys/` |
| [patterns.md](common/patterns.md) | Reusable architecture and reliability patterns |
| [performance.md](common/performance.md) | Measure-first performance and agent context budgets |
| [agents.md](common/agents.md) | Delegation, parallelism, confirmation and memory updates |
| [decision-gates.md](common/decision-gates.md) | When to stop and ask before acting |
| [skill-guide.md](common/skill-guide.md) | Routing table from situations to built-in skills |
| [communication.md](common/communication.md) | Status updates, asking questions, reporting problems and handoffs |
| [tool-routing.md](common/tool-routing.md) | Choosing dedicated tools vs shell, parallel calls and safe commands |
| [platform-compatibility.md](common/platform-compatibility.md) | Cross-platform paths, shells, wrappers and tests |
| [containers.md](common/containers.md) | Dockerfile/compose reproducibility, security and verification |
| [observability.md](common/observability.md) | Logs, metrics, traces, alerts, redaction and verification |
| [accessibility.md](common/accessibility.md) | WCAG 2.2 AA checklist, keyboard/focus, ARIA and verification |
| [database-migrations.md](common/database-migrations.md) | Expand-contract, backups, idempotency, rollback and validation |

## Layering and Precedence

1. `common/` defines universal defaults.
2. Language/domain packs extend `common/` and take precedence where idioms differ (specific overrides general).
3. Project rules under `.agents/rules/` may add stricter project-specific constraints; they must not weaken security or safety constraints.
4. Every rule should be actionable: include a concrete check or command and a clear pass/fail or blocking condition where possible.

Projects select rule packs in `.agents/targets.json` (`"packs": ["rules/common", "rules/rust", ...]`). `init --languages rust,shell` appends `rules/<lang>` entries to that list. Materializing the selected files into `.agents/` is part of the non-MCP sync roadmap; until then copy/adapt the selected packs manually and record them in `.agents/`.
