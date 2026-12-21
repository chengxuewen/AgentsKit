# packs

Built-in AgentsKit preset library: curated canonical sources for rules, skills, expert roles, expert teams and memory templates, plus the MCP pin catalog and default targets. Use these as starting presets for consumer projects and as a reference for adapting project-specific governance.

## Layout

```text
packs/
  targets/default.json       default host declarations (schema 3)
  mcp/servers.json           schema 2 built-in MCP pin catalog (4 servers)
  rules/                     rule packs: common + language/domain layers
    common/                  language-agnostic baseline rules (15 files)
    cpp/ csharp/ dart/ golang/ java/ kotlin/ perl/ php/ python/ rust/ swift/ typescript/ web/
  skills/<name>/SKILL.md     workflow/engineering/governance skills (32 skills)
  agents/<role>.md           expert role cards (24 roles)
  teams/<team>.md            expert team orchestrations (7 teams)
  memorys/                   memory templates (status/conventions/decisions/pitfalls/backlog)
  NOTICE.md                  provenance, inspirations and third-party licenses
```

## Preset Catalog

### Rules (`packs/rules/`)

- **Common (15 files)**: `coding-style`, `constraints`, `security`, `testing`, `code-review`, `development-workflow`, `edit-safety`, `git-workflow`, `hooks`, `lesson-memory`, `patterns`, `performance`, `agents`, `decision-gates`, `skill-guide`.
- **Language/domain packs (13)**: C++, C#, Dart/Flutter, Go, Java, Kotlin, Perl, PHP, Python, Rust, Swift, TypeScript/JavaScript and Web. Each language pack has `coding-style`, `testing`, `patterns`, `security`, `hooks`; `web/` adds `design-quality` and `performance`. Language rules carry `paths:` frontmatter and extend `common/`.
- See [rules/README.md](rules/README.md) for layering/precedence guidance.

### Skills (`packs/skills/`, 32)

- **Workflow**: `using-skills`, `brainstorming`, `writing-plans`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `think-before-act`, `skill-router`.
- **Quality/testing/debug**: `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `test-harness`, `code-simplification`, `incremental-implementation`.
- **Engineering/operations/design**: `api-interface-design`, `source-driven-development`, `browser-testing`, `frontend-design`, `performance-optimization`, `security-hardening`, `ci-cd-automation`, `context-engineering`.
- **Git/meta/governance**: `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`, `repo-audit`, `doc-audit`, `lesson-review`, `ecosystem-scan`, `self-governance`.
- See [skills/README.md](skills/README.md) for the catalog table.

### Experts / Roles (`packs/agents/`, 24)

Leads: `tech-lead`, `review-lead`, `design-lead`. Specialists: `planner`, `architect`, `researcher`, `api-designer`, `tdd-guide`, `code-reviewer`, `security-reviewer`, `performance-reviewer`, `doc-reviewer`, `doc-updater`, `build-error-resolver`, `e2e-runner`, `refactor-cleaner`, `frontend-engineer`, `accessibility-reviewer`, `release-reviewer`, plus language reviewers `python-reviewer`, `rust-reviewer`, `typescript-reviewer`, `cpp-reviewer`, `go-reviewer`.

Role cards declare `mode`, `read_only`, `tools`, `skills` and `model`. Read-only roles deny edit/write/shell tools; experts never bypass project constraints or approval gates. See [agents/README.md](agents/README.md).

### Expert Teams (`packs/teams/`, 7)

`feature-delivery-team`, `debugging-response-team`, `code-review-board`, `security-audit-team`, `release-readiness-team`, `docs-governance-team` and `ui-design-team`. Each team declares a `lead`, `members` and shared `skills`, plus workflow, exit criteria and when not to use. See [teams/README.md](teams/README.md).

### Memory Templates (`packs/memorys/`)

`status.md`, `conventions.md`, `decisions.md`, `pitfalls.md`, `backlog.md` with consistent ID/evidence formats. Markdown is the single source; AgentsKit has no storage backend, locks, leases or external memory engine.

### Targets and MCP

- `targets/default.json`: default host declarations (schema 3); `init` copies it and enables hosts selected by `--hosts` / languages by `--languages` (appends `rules/<lang>` metadata).
- `mcp/servers.json`: schema 2 built-in MCP pin catalog (`local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`); no secrets or machine paths.

## Selection and Materialization Status

In v0.1.0 code, `init` reads `packs/targets/default.json` and `packs/mcp/servers.json` and writes the MCP-complete skeleton; it does **not** yet copy rules/skills/agents/teams/memory files into consumer `.agents/`. Full non-MCP materialization/rendering/drift is tracked in the roadmap (ADR-0016 and backlog). Until then, projects select pack names in `.agents/targets.json` (`"packs": ["rules/common", "rules/rust", "skills/test-driven-development", ...]`) and copy/adapt the chosen files into `.agents/` manually, keeping `.agents/` as the single source of truth.

## Rules for Contributors

- Packs are kit-managed canonical sources; projects preserve local modifications via `kit.lock`/`upgrade` (upgrade implementation pending).
- Never store real secrets, private tokens, intranet URLs or machine-specific paths here.
- Generated files must not embed the kit version; only `kit.lock` records version.
- Default pack language is English; locale-specific packs may be added under explicit locale paths without changing the protocol.
- Adding/changing a pack requires tests (`tests/test_presets.py`) and a CHANGELOG entry. Validate frontmatter, unique names, role/team references and read-only tool boundaries before committing.
- Keep skills focused (under ~500 lines) with trigger-rich descriptions; move deep detail to references loaded on demand.
- Record third-party inspiration/attribution in [NOTICE.md](NOTICE.md); do not import unreviewed external scripts or prompts.
