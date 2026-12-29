# packs

Built-in AgentsKit preset catalog/distribution layer: thin metadata (`index.json`, profiles, default targets, MCP pin catalog, optional policy), category docs and memory templates. Rule/skill/role/team preset content is single-sourced under `.agents/` in the AgentsKit authoring repository and assembled into the logical embedded `packs/` tree at release build time (ADR-0029/ADR-0030); use them as starting presets for consumer projects and as a reference for adapting project-specific governance.

## Layout

```text
.agents/                     single authoring source for governance content in this repo
  rules/                     built-in rule pack content: common + 16 language/domain layers
    common/                  language-agnostic baseline rules (22 files)
    c/ cpp/ ... web/         language/domain packs (extends common)
    agentskit/               AgentsKit-repository project-specific rules (not a built-in pack)
  skills/<name>/SKILL.md     layered skills (8 thin workflow entry skills + 50 specialist skills)
  agents/<role>.md           expert role cards (27 roles + local maintainer.md)
  teams/<team>.md            expert team orchestrations (10 teams)
  memorys/                   this repository's canonical project memory (state, not templates)

packs/                       thin catalog/distribution metadata (no content duplication)
  targets/default.json       default host declarations (schema 3)
  mcp/servers.json           schema 2 built-in MCP pin catalog (4 servers)
  memorys/                   memory templates (status/conventions/decisions/pitfalls/backlog/history-archive)
  index.json                 machine-readable catalog (logical paths resolved to .agents/ in checkout)
  profiles/                  selection profiles: minimal/standard/product-delivery/frontend/backend-security/full
  optional/                  namespace and policy for non-default domain/third-party packs
  rules/ skills/ agents/ teams/README.md   preset catalog/layering docs
  EVALUATION.md              offline trigger/behaviour evaluation guidance
  NOTICE.md                  provenance, inspirations and third-party licenses
```

Release artifacts embed a complete logical `packs/` asset tree assembled from `.agents/` content (per `packs/index.json`) plus this thin metadata/template layer, so consumer projects keep the stable `packs/rules|skills|agents|teams|memorys/...` paths without any duplicate authoring files in this repository.

## Preset Catalog

### Rules (`packs/rules/`)

- **Common (22 files)**: `coding-style`, `constraints`, `security`, `testing`, `code-review`, `development-workflow`, `edit-safety`, `git-workflow`, `hooks`, `lesson-memory`, `patterns`, `performance`, `agents`, `decision-gates`, `skill-guide`, `communication`, `tool-routing`, `platform-compatibility`, `containers`, `observability`, `accessibility`, `database-migrations`.
- **Language/domain packs (16)**: C, C++, C#, Dart/Flutter, Go, Java, Kotlin, Perl, PHP, Python, Rust, Shell/Bash, SQL, Swift, TypeScript/JavaScript and Web. Each language/domain pack has `coding-style`, `testing`, `patterns`, `security`, `hooks`; `web/` adds `design-quality`, `performance` and `accessibility`. Language rules carry `paths:` frontmatter and extend `common/`. 105 rule files total.
- See [rules/README.md](rules/README.md) for layering/precedence guidance.

### Skills (`packs/skills/`, 58 = 8 workflow entries + 50 specialists)

- **Workflow entry layer (8, `tier: workflow`)**: `deliver-feature`, `review-change`, `debug-fix`, `refactor-architecture`, `ui-delivery`, `security-release`, `research-decide`, `docs-governance`. Each entry is a thin orchestration contract with a user-visible plan, phase flow, loading contract and `requires` specialist skill list; see [docs/11-workflow-layering.md](../docs/11-workflow-layering.md) and [ADR-0037](../docs/adr/0037-layered-workflow-entry-skills.md). Installing a workflow pack automatically installs its required specialist skill packs.
- **Specialist workflow/meta (12)**: `using-skills`, `brainstorming`, `writing-plans`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `think-before-act`, `skill-router`, `spec-driven-development`, `domain-modeling`, `handoff`, `research`.
- **Quality/testing/debug**: `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `test-harness`, `doubt-driven-development`, `code-simplification`, `incremental-implementation`.
- **Engineering/operations/design**: `api-interface-design`, `codebase-design`, `prototype`, `source-driven-development`, `browser-testing`, `frontend-design`, `accessibility-engineering`, `performance-optimization`, `observability-and-instrumentation`, `security-hardening`, `mcp-server-builder`, `deprecation-and-migration`, `shipping-and-launch`, `ci-cd-automation`, `context-engineering`.
- **Solo product delivery pipeline**: `spec-driven-development` -> `api-interface-design` -> `frontend-design` -> `incremental-implementation` -> `browser-testing` -> `shipping-and-launch` (aliases `api-and-interface-design`, `frontend-ui-engineering`, `browser-testing-with-devtools` map to the canonical skills; use the `product-delivery` profile for a focused single-developer bundle). UI work follows an anti-AI-template explore/define/deliver loop with human-owned direction/taste and independent screenshot-only `design-reviewer` scoring.
- **Git/meta/governance**: `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`, `documentation-and-adrs`, `repo-audit`, `doc-audit`, `lesson-review`, `session-diagnosis`, `ecosystem-scan`, `self-governance`, `adjudication-walkthrough`, `memory-curation`.
- See [skills/README.md](skills/README.md) for the catalog table.

### Experts / Roles (`packs/agents/`, 27)

Leads: `tech-lead`, `review-lead`, `design-lead`. Specialists: `planner`, `architect`, `researcher`, `api-designer`, `tdd-guide`, `test-engineer`, `code-reviewer`, `security-reviewer`, `performance-reviewer`, `sre-reviewer`, `doc-reviewer`, `doc-updater`, `build-error-resolver`, `e2e-runner`, `refactor-cleaner`, `frontend-engineer`, `design-reviewer`, `accessibility-reviewer`, `release-reviewer`, plus language reviewers `python-reviewer`, `rust-reviewer`, `typescript-reviewer`, `cpp-reviewer`, `go-reviewer`.

Role cards declare `mode`, `read_only`, `tools`, `skills` and `model`, plus structured `Output format`, `Stop conditions and obstacles` and `When not to use` sections. Read-only roles deny edit/write/shell tools; experts never bypass project constraints or approval gates. See [agents/README.md](agents/README.md).

### Expert Teams (`packs/teams/`, 10)

`feature-delivery-team`, `debugging-response-team`, `code-review-board`, `security-audit-team`, `release-readiness-team`, `docs-governance-team`, `ui-design-team`, `architecture-review-team`, `migration-team` and `incident-postmortem-team`; `feature-delivery-team` shares the six-phase solo-product-delivery skill sequence for multi-step work, while `ui-design-team` runs the explore/define/deliver visual loop with `design-reviewer` screenshot-only scoring. Each team declares a `lead`, `members`, shared `skills`, plus `when_not_to_use`, `max_rounds`, `stop_conditions`, `handoff` and `deliverables`. See [teams/README.md](teams/README.md).

### Memory Templates (`packs/memorys/`)

`status.md`, `conventions.md`, `decisions.md`, `pitfalls.md`, `backlog.md`, `history-archive.md` with consistent ID/evidence formats; optional `memory_lint.profile=structured` validates structured IDs/chunks/index/citations/size/evidence/digest (ADR-0052). Markdown is the single canonical source; AgentsKit embeds no storage engine, locks or leases; external memory backends are optional user-installed MCP tools selected through `targets.json.memory` (ADR-0027).

### Index, Profiles, Optional Packs and Evaluation

- [`index.json`](index.json) is the machine-readable catalog of built-in rules/skills/agents/teams/memory/config entries (workflow skill entries mirror `tier`/`requires` as pack ids); optional packs are excluded until promoted.
- [`profiles/`](profiles/full.json) provide `minimal`, `standard`, `product-delivery`, `frontend`, `backend-security` and `full` selection profiles (IDs reference `index.json`); profiles are reference-closed across workflow skill `requires` and role/team/skill dependencies; all six profiles include the eight workflow entry skills. `product-delivery` is the single-developer end-to-end bundle (six-phase pipeline plus quality/safety support). Inspect with `agents-kit packs list [--kind KIND] [--json]` and `agents-kit packs info <profile|pack-id> [--json]`; install with `agents-kit packs install <profile|pack-id...>`.
- [`optional/`](optional/README.md) holds the policy, metadata template and future namespace for non-default domain/third-party packs.
- [`EVALUATION.md`](EVALUATION.md) documents offline trigger/behaviour evaluation, budgets and anti-patterns; CI remains offline/static.

### Targets and MCP

- `targets/default.json`: default host declarations (schema 3); `init` copies it and enables hosts selected by `--hosts` / languages by `--languages` (appends `rules/<lang>` metadata).
- `mcp/servers.json`: schema 2 built-in MCP pin catalog (`local-codegraph`, `local-playwright`, `local-serena`, `local-mcap`); no secrets or machine paths.

## Selection and Materialization Status

`agents-kit init` creates the MCP-complete skeleton (`packs/targets/default.json` + `packs/mcp/servers.json`) and materializes declared initial rule packs (`rules/common` + `--languages rules/<lang>`); other presets are installed with `agents-kit packs install <profile|pack-id...>`, which expands workflow skill `requires` transitively so selecting a workflow also installs its specialist skill packs, materializes selected rules/skills/agents/teams/memory files from logical `packs/` assets (`.agents/` authoring source in checkout; complete embedded `packs/` tree in releases) byte-safely (binary assets/executable modes preserved for filesystem resources), supports `--only`/`--dry-run`/`--diff`/`--force`/`--adopt` and `--declared` (refresh the pack ids declared in `targets.json.packs`), updates `targets.json.packs`, and records conflict-safe `packs` metadata in `.agents/kit.lock` (dev mode does not write `kit.lock`). `agents-kit sync` renders MCP plus OpenCode/CodeBuddy/Qoder adapters and root AGENTS marker regions (`agents-skills`/`agents-memory`/`agents-mcp`); `check` verifies adapter/marker drift and pack-ledger hashes; stale host outputs require `sync --prune` (ADR-0019/ADR-0021). This repository self-hosts the full capability profile (`packs install full --only rules,skills,agents,teams`: all 17 rule packs, 58 skills = 8 workflow entries + 50 specialists, 27 pack role cards (plus the local maintainer role = 28 rendered OpenCode cards), 10 teams; `memorys/*` remain templates) directly from the single `.agents/` authoring source with zero overrides and no duplicated content under `packs/`; `.agents/kit.lock` records the 112 declared pack ids / 200 materialized files. Project-specific rules belong in project-owned dirs such as `.agents/rules/agentskit/`; `check` warns `PACK_SOURCE_UPDATED` when source outpaces the ledger in consumer projects, `status --json.lock.packs_health` reports health, and `--dry-run --diff` shows upstream changes against recorded overrides without auto-merging (ADR-0024/ADR-0028/ADR-0029). Explicit multi-level submodule/nested workspaces use `.agents/workspace.json` + `agents-kit workspace list/validate/check/sync` (ADR-0020) to aggregate member governance into the root generated layer while keeping children read-only. Pack `upgrade`/3-way merge is implemented (ADR-0039: read-only dry-run, strict fail-closed apply, opt-in `.rej` rejects, mapped `lock.files` template targets and durable transaction journal).

## Rules for Contributors

- Rule/skill/role/team preset content is authored under `.agents/` (single source); only edit `packs/` for catalog/profiles/targets/MCP/memory templates/metadata and docs. After changing `.agents/` preset content run `packs install --declared` in this repository to refresh ledger/metadata; do not copy content back into `packs/`. Consumer projects preserve local modifications via `kit.lock`/`packs install` conflict checks and `--adopt` recorded overrides (`overridden: true`), preferring project-owned rule dirs/files over whole-file overrides. `upgrade`/3-way merge is implemented (ADR-0039); keep declared pack metadata/lock in sync with `packs install --declared`.
- Never store real secrets, private tokens, intranet URLs or machine-specific paths here.
- Generated files must not embed the kit version; only `kit.lock` records version.
- Default pack language is English; locale-specific packs may be added under explicit locale paths without changing the protocol.
- Adding/changing a pack requires tests (`tests/test_presets.py`) and a CHANGELOG entry. Validate frontmatter, unique names, role/team references, workflow `tier`/`requires` metadata and two-layer rules, read-only tool boundaries, description budgets, `index.json` and `profiles/` closure consistency before committing.
- Keep skills focused (under ~500 lines) with trigger-rich descriptions; move deep detail to references loaded on demand. Prefer extending a specialist skill; add a workflow entry only for a recurring end-to-end intent spanning multiple specialists, and keep workflow bodies thin and inspectable (no hidden recursive calls).
- Record third-party inspiration/attribution in [NOTICE.md](NOTICE.md); do not import unreviewed external scripts or prompts. Put non-default domain/third-party content in `optional/` after license/security review.
