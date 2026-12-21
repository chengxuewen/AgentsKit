# packs

Built-in AgentsKit preset library: curated canonical sources for rules, skills, expert roles, expert teams and memory templates, plus the MCP pin catalog and default targets. Use these as starting presets for consumer projects and as a reference for adapting project-specific governance.

## Layout

```text
packs/
  targets/default.json       default host declarations (schema 3)
  mcp/servers.json           schema 2 built-in MCP pin catalog (4 servers)
  rules/                     rule packs: common + language/domain layers
    common/                  language-agnostic baseline rules (22 files)
    c/ cpp/ csharp/ dart/ golang/ java/ kotlin/ perl/ php/ python/ rust/ shell/ sql/ swift/ typescript/ web/
  skills/<name>/SKILL.md     workflow/engineering/governance/design/operations skills (46 skills)
  agents/<role>.md           expert role cards (26 roles with output/stop contracts)
  teams/<team>.md            expert team orchestrations (10 teams with stop/handoff metadata)
  memorys/                   memory templates (status/conventions/decisions/pitfalls/backlog)
  index.json                 machine-readable catalog (ids/kinds/categories/summaries)
  profiles/                  selection profiles: minimal/standard/frontend/backend-security/full
  optional/                  namespace and policy for non-default domain/third-party packs
  EVALUATION.md              offline trigger/behaviour evaluation guidance
  NOTICE.md                  provenance, inspirations and third-party licenses
```

## Preset Catalog

### Rules (`packs/rules/`)

- **Common (22 files)**: `coding-style`, `constraints`, `security`, `testing`, `code-review`, `development-workflow`, `edit-safety`, `git-workflow`, `hooks`, `lesson-memory`, `patterns`, `performance`, `agents`, `decision-gates`, `skill-guide`, `communication`, `tool-routing`, `platform-compatibility`, `containers`, `observability`, `accessibility`, `database-migrations`.
- **Language/domain packs (16)**: C, C++, C#, Dart/Flutter, Go, Java, Kotlin, Perl, PHP, Python, Rust, Shell/Bash, SQL, Swift, TypeScript/JavaScript and Web. Each language/domain pack has `coding-style`, `testing`, `patterns`, `security`, `hooks`; `web/` adds `design-quality`, `performance` and `accessibility`. Language rules carry `paths:` frontmatter and extend `common/`. 105 rule files total.
- See [rules/README.md](rules/README.md) for layering/precedence guidance.

### Skills (`packs/skills/`, 46)

- **Workflow**: `using-skills`, `brainstorming`, `writing-plans`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `think-before-act`, `skill-router`, `spec-driven-development`, `domain-modeling`, `handoff`, `research`.
- **Quality/testing/debug**: `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `test-harness`, `doubt-driven-development`, `code-simplification`, `incremental-implementation`.
- **Engineering/operations/design**: `api-interface-design`, `source-driven-development`, `browser-testing`, `frontend-design`, `accessibility-engineering`, `performance-optimization`, `observability-and-instrumentation`, `security-hardening`, `mcp-server-builder`, `deprecation-and-migration`, `shipping-and-launch`, `ci-cd-automation`, `context-engineering`.
- **Git/meta/governance**: `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`, `documentation-and-adrs`, `repo-audit`, `doc-audit`, `lesson-review`, `session-diagnosis`, `ecosystem-scan`, `self-governance`, `adjudication-walkthrough`, `memory-curation`.
- See [skills/README.md](skills/README.md) for the catalog table.

### Experts / Roles (`packs/agents/`, 26)

Leads: `tech-lead`, `review-lead`, `design-lead`. Specialists: `planner`, `architect`, `researcher`, `api-designer`, `tdd-guide`, `test-engineer`, `code-reviewer`, `security-reviewer`, `performance-reviewer`, `sre-reviewer`, `doc-reviewer`, `doc-updater`, `build-error-resolver`, `e2e-runner`, `refactor-cleaner`, `frontend-engineer`, `accessibility-reviewer`, `release-reviewer`, plus language reviewers `python-reviewer`, `rust-reviewer`, `typescript-reviewer`, `cpp-reviewer`, `go-reviewer`.

Role cards declare `mode`, `read_only`, `tools`, `skills` and `model`, plus structured `Output format`, `Stop conditions and obstacles` and `When not to use` sections. Read-only roles deny edit/write/shell tools; experts never bypass project constraints or approval gates. See [agents/README.md](agents/README.md).

### Expert Teams (`packs/teams/`, 10)

`feature-delivery-team`, `debugging-response-team`, `code-review-board`, `security-audit-team`, `release-readiness-team`, `docs-governance-team`, `ui-design-team`, `architecture-review-team`, `migration-team` and `incident-postmortem-team`. Each team declares a `lead`, `members`, shared `skills`, plus `when_not_to_use`, `max_rounds`, `stop_conditions`, `handoff` and `deliverables`. See [teams/README.md](teams/README.md).

### Memory Templates (`packs/memorys/`)

`status.md`, `conventions.md`, `decisions.md`, `pitfalls.md`, `backlog.md` with consistent ID/evidence formats. Markdown is the single source; AgentsKit has no storage backend, locks, leases or external memory engine.

### Index, Profiles, Optional Packs and Evaluation

- [`index.json`](index.json) is the machine-readable catalog of built-in rules/skills/agents/teams/memory/config entries; optional packs are excluded until promoted.
- [`profiles/`](profiles/full.json) provide `minimal`, `standard`, `frontend`, `backend-security` and `full` selection profiles (IDs reference `index.json`); profiles are reference-closed across role/team/skill dependencies. Install with `agents-kit packs install <profile|pack-id...>`.
- [`optional/`](optional/README.md) holds the policy, metadata template and future namespace for non-default domain/third-party packs.
- [`EVALUATION.md`](EVALUATION.md) documents offline trigger/behaviour evaluation, budgets and anti-patterns; CI remains offline/static.

### Targets and MCP

- `targets/default.json`: default host declarations (schema 3); `init` copies it and enables hosts selected by `--hosts` / languages by `--languages` (appends `rules/<lang>` metadata).
- `mcp/servers.json`: schema 2 built-in MCP pin catalog (`local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`); no secrets or machine paths.

## Selection and Materialization Status

`agents-kit init` creates the MCP-complete skeleton (`packs/targets/default.json` + `packs/mcp/servers.json`) and materializes declared initial rule packs (`rules/common` + `--languages rules/<lang>`); other presets are installed with `agents-kit packs install <profile|pack-id...>`, which materializes selected rules/skills/agents/teams/memory files from embedded `packs/` byte-safely (binary assets/executable modes preserved for filesystem resources), supports `--only`/`--dry-run`/`--diff`/`--force`/`--adopt`, updates `targets.json.packs`, and records conflict-safe `packs` metadata in `.agents/kit.lock` (dev mode does not write `kit.lock`). `agents-kit sync` renders MCP plus OpenCode/CodeBuddy/Qoder adapters and root AGENTS marker regions; `check` verifies adapter/marker drift and pack-ledger hashes; stale host outputs require `sync --prune` (ADR-0019/ADR-0021). This repository self-hosts its declared packs via a tracked `.agents/kit.lock`: `agents-kit packs install --adopt <declared pack ids>` installs missing pack files and records existing customizations as explicit `overridden: true` entries (ADR-0024). Explicit multi-level submodule/nested workspaces use `.agents/workspace.json` + `agents-kit workspace list/validate/check/sync` (ADR-0020) to aggregate member governance into the root generated layer while keeping children read-only. Pack `upgrade`/3-way merge remains roadmap work.

## Rules for Contributors

- Packs are kit-managed canonical sources; projects preserve local modifications via `kit.lock`/`packs install` conflict checks and `--adopt` recorded overrides (`overridden: true`); `upgrade`/3-way merge remains pending.
- Never store real secrets, private tokens, intranet URLs or machine-specific paths here.
- Generated files must not embed the kit version; only `kit.lock` records version.
- Default pack language is English; locale-specific packs may be added under explicit locale paths without changing the protocol.
- Adding/changing a pack requires tests (`tests/test_presets.py`) and a CHANGELOG entry. Validate frontmatter, unique names, role/team references, read-only tool boundaries, description budgets, `index.json` and `profiles/` consistency before committing.
- Keep skills focused (under ~500 lines) with trigger-rich descriptions; move deep detail to references loaded on demand.
- Record third-party inspiration/attribution in [NOTICE.md](NOTICE.md); do not import unreviewed external scripts or prompts. Put non-default domain/third-party content in `optional/` after license/security review.
