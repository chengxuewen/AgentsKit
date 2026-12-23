# 09 · Preset Landscape: Local Workspaces and Community Projects

English | [简体中文](zh-CN/09-preset-landscape.md)

This document records the research behind the built-in preset library in [`packs/`](../packs/README.md) (see [ADR-0017](adr/0017-built-in-preset-library.md)). The goal was to learn from existing workspaces and community agent projects, then curate a portable, validated preset set instead of dumping every found file.

## 1. What We Surveyed

### 1.1 Local workspaces (machine survey, 2026-12-21)

- **~20 `.agents/` trees** under work/WorkBuddy directories (including nested subprojects and WorkBuddy copies), e.g. MediaServo, PolyOrch, VisiaEngine, AUDESYS, weftik, CxxKit, HWUV3D, DouChuan3DDocs, 3DPProject, MSRCS-HUB, ms_rtc; 16 of them contain `.agents/skills/` (287 skill directories, 118 unique skill names after deduplication).
- **118 unique skill names** across those trees include reusable workflow/engineering/governance skills (`think-before-act`, `skill-router`, `lesson-review`, `doc-audit`, `ecosystem-scan`, `test-harness`, `security-hardening`, `browser-testing`, `ci-cd-automation`, `incremental-implementation`, `api-interface-design`, `source-driven-development`, `performance-optimization`, etc.), plus large tool-specific families (Xmake 60+, Qt 10+, OpenSpec, industrial/domain references).
- **14 rule pack languages/domains**: `common`, `cpp`, `csharp`, `dart`, `golang`, `java`, `kotlin`, `perl`, `php`, `python`, `rust`, `swift`, `typescript`, `web` (some repos also have `zh` translations). Common rule names observed across repos included `agents`, `code-review`, `coding-style`, `constraints`, `decision-gates`, `development-workflow`, `edit-safety`, `git-workflow`, `hooks`, `lesson-memory`, `patterns`, `performance`, `security`, `skill-guide`, `testing` (21 names total including project-specific Docker/platform/communication files).
- **Roles and teams**: other `.agents/` trees referenced shared role names (`planner`, `architect`, `tdd-guide`, `code-reviewer`, `security-reviewer`, `build-error-resolver`, `e2e-runner`, `refactor-cleaner`, `doc-updater`, language reviewers) in rules but had no role-card directories. WorkBuddy/CodeBuddy had **16 cached experts**: 13 single-agent experts and 3 team-type plugins (`ui-design-fullstack-team` 4 roles, `mn-team-lunwen` 6 roles, `fbsir-eight-seat-board` 9 roles) with explicit lead/members/handoff protocols.
- **Machine-wide agent assets**: `~/.agents/skills` (32 dirs, mostly NocoBase domain skills + `orca-cli`), `~/.codebuddy/skills-marketplace/skills` (295 marketplace skill directories), `~/.workbuddy/skills` (16), `~/.qoder-cn/skills` (10), `~/.junie/skills` (30), `~/.qwen/skills` (30), `~/.cache/opencode/skills` (4), plus `~/.trae-cn/builtin_skills` (4). These show breadth in consumer/domain skills but also heavy overlap and vendor/account dependencies.

### 1.2 Community projects

- **[Superpowers](https://github.com/obra/superpowers)** (MIT, v7.1.0, 15 skills): complete software-development workflow—`using-superpowers`, `brainstorming`, `writing-plans`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`, `diagnosing-superpowers`. Key patterns: skill-first trigger rule, approval/design before code, TDD iron law, evidence-before-claims, review severity loop, progressive disclosure and session-start hook.
- **[Anthropic Agent Skills](https://github.com/anthropics/skills)** (19 skills, per-folder licenses; Agent Skills specification/best practices): trigger-rich `name`/`description`, concise `SKILL.md` under ~500 lines, references loaded on demand, skill authoring/evaluation, examples like `skill-creator`, `frontend-design`, `mcp-builder`, document skills. Best-practice guidance emphasizes adding only what the model does not already know and testing skills with realistic prompts.
- **Role/agent collections**: [agency-agents](https://github.com/msitarzewski/agency-agents) (MIT, 230+ personas/16 divisions), [wshobson/agents](https://github.com/wshobson/agents) (MIT, ~199 agents + ~186 skills + commands in installable plugins), [VoltAgent/awesome-claude-code-subagents](https://github.com/VoltAgent/awesome-claude-code-subagents) (MIT, 160+ subagents in 10 categories). Lessons: role-specific permissions/read-only boundaries, category/plugin-style selective install (avoid loading hundreds of descriptions at once), orchestration/meta roles, and model/tier routing.
- **Other ecosystem tools**: rulesync/ruler/pre-commit/spec-kit patterns for project-level versioned generation and locks; skills directories (e.g. VoltAgent/claude-code-skills, awesome-claude-code, ComposioHQ/awesome-claude-skills) for discovery; local OpenSpec workflow skills for spec-driven changes (left optional because they depend on the OpenSpec CLI).

## 2. Key Findings

1. **Rules are naturally layered**: a compact `common/` baseline (safety, coding style, testing, security, review, workflow, edit safety, git, hooks, lessons, patterns, performance, orchestration, decision gates, skill routing) plus language packs with `paths:` metadata and specific-overrides-general precedence scales well.
2. **A small set of process skills carries most value**: brainstorm/plan/execute/TDD/debug/verify/review/write-skills covers the high-leverage discipline across projects; Superpowers demonstrates that mandatory skill triggers and explicit stop gates change agent behavior more than more checklists.
3. **Skills need trigger-rich descriptions and progressive disclosure**: descriptions are the only pre-load metadata; keep bodies focused (<~500 lines) and move deep references to files loaded on demand. Avoid skills that restate model defaults.
4. **Experts need permission boundaries**: read-only reviewers/planners/architects should deny edit/write/shell; write-capable roles need clear scope and confirmation gates. Language-specific reviewers and specialist lenses (security/performance/docs/a11y) are more reusable than one giant reviewer.
5. **Expert teams are orchestration metadata**: the useful pattern is `lead` + `members` + shared `skills` + phases + exit criteria + handoff rules, as seen in WorkBuddy teams and agency/plugin orchestrators. Avoid simulating absent specialists or turning teams into daemons/gateways.
6. **Curate and attribute**: community catalogs are large and overlapping; context budgets are limited. Keep generic, portable skills/rules/roles/teams in built-ins, leave vendor/tool-specific packs (Xmake, Qt, NocoBase, industrial references) and external-CLI workflows optional/future, and record provenance/licenses in [`packs/NOTICE.md`](../packs/NOTICE.md).
7. **Existing workspaces contain hard-won pitfalls**: local rule files show recurring practical lessons (verify immediately after edits, avoid broad `pkill -f`, check pipe exit codes, preserve platform/version constraints, distinguish shell/tool quirks from root causes). These were generalized into common rules and skills instead of copying project-specific incident logs.

## 3. What Was Added to AgentsKit Presets

| Area | Location | Contents |
|---|---|---|
| Rules | [`packs/rules/`](../packs/rules/README.md) | 22 common rules + 16 language/domain packs (83 language/domain files; 105 rule files total) |
| Skills | [`packs/skills/`](../packs/skills/README.md) | 56 skills: 8 thin workflow entry skills ([11-workflow-layering.md](11-workflow-layering.md), ADR-0037) + 48 specialist skills across quality, engineering, operations, design and governance; aligned with mattpocock/skills engineering disciplines (ADR-0034) |
| Experts / roles | [`packs/agents/`](../packs/agents/README.md) | 27 role cards (3 leads + 24 specialists/reviewers) with Output format / Stop / When-not-to-use contracts; read-only roles deny edit/write/shell |
| Expert teams | [`packs/teams/`](../packs/teams/README.md) | 10 teams: feature delivery, debugging response, code review board, security audit, release readiness, docs/governance, UI design, architecture review, migration, incident postmortem; all expose stop/round/handoff/deliverable metadata |
| Metadata/selection | [`packs/index.json`](../packs/index.json), [`packs/profiles/`](../packs/profiles/full.json), [`packs/optional/`](../packs/optional/README.md), [`packs/EVALUATION.md`](../packs/EVALUATION.md) | Machine-readable catalog; minimal/standard/product-delivery/frontend/backend-security/full profiles; optional namespace policy/template; offline evaluation guidance |
| Memory templates | [`packs/memorys/`](../packs/memorys/README.md) | status, conventions, decisions, pitfalls, backlog templates |
| Validation | [`tests/test_presets.py`](../tests/test_presets.py) | Frontmatter/uniqueness/reference/read-only/output-stop contracts/team metadata/budgets/similarity/index-profiles/optional isolation checks (stdlib unittest) |
| Protocol | [`PROTOCOL.md`](../PROTOCOL.md) | Optional `.agents/teams/<team>.md` and packs/teams/index/profile/optional documentation |

### Layered Workflow Entry Skills

To keep the deep specialist library approachable, [ADR-0037](adr/0037-layered-workflow-entry-skills.md) adds a small front door of 8 thin workflow entry skills (`tier: workflow`): `deliver-feature`, `review-change`, `debug-fix`, `refactor-architecture`, `ui-delivery`, `security-release`, `research-decide` and `docs-governance`. Each entry declares `requires` specialist skills, shows a user-visible plan, loads specialists only when phases start, allows skip/override and falls back to `skill-router`/`using-skills`. Specialist skills remain directly callable. `packs install` transitively installs required specialist skill packs for a selected workflow; profiles are reference-closed across workflow requires; generated root skill markers list entry workflows first. See [11-workflow-layering.md](11-workflow-layering.md).

### Single-Developer Product Delivery Pipeline

A single developer can cover a complete product lifecycle with six core skills, in order:

1. `spec-driven-development`: turn an idea into `requirements.md`, `design.md` and `tasks.md`.
2. `api-interface-design`: map module/data/call boundaries and fix contracts before implementation.
3. `frontend-design`: run a double-diamond-inspired explore/define/deliver UI loop with human-owned taste/direction, independent screenshot-only `design-reviewer` scoring and purposeful imagery/motion rather than a fixed template.
4. `incremental-implementation`: implement and verify small vertical slices immediately.
5. `browser-testing`: drive a real browser/DevTools flow for clicks, console/network evidence and failure logs/screenshots.
6. `shipping-and-launch`: verify environment variables, build artifacts, rollback plan and release evidence.

`feature-delivery-team` shares this six-skill sequence for multi-step work, and [`packs/profiles/product-delivery.json`](../packs/profiles/product-delivery.json) bundles the pipeline with supporting quality/safety skills, `rules/common` + `rules/web` and memory templates for solo projects. Common workflow aliases map to canonical skill names: `api-and-interface-design` -> `api-interface-design`, `frontend-ui-engineering` -> `frontend-design`, `browser-testing-with-devtools` -> `browser-testing`.

### Anti-AI-Template Visual Design Loop

Because models predict common token-safe choices, the UI presets explicitly counter homogenization (`frontend-design`, `rules/web/design-quality.md`, `ui-design-team`):

1. **Explore (diverge)**: gather references/moodboard, declare style constraints and anti-patterns, produce three genuinely distinct style territories and let the human choose the direction/taste.
2. **Define (converge)**: turn the chosen direction into tokens/typography/layout/component states; implement in slices, capture desktop/mobile/key-state screenshots and run independent screenshot-only `design-reviewer` scoring (average >= 4, no dimension <= 2, max three rounds).
3. **Deliver (polish)**: subtract redundant elements, add only purposeful product-specific imagery/3D/texture or motion, remove known AI-generated tells (purple gradient heroes, glowing blobs, uniform card grids, stock icon rows, random glassmorphism), then verify browser/accessibility/performance with before/after evidence.

The human owns brand direction and taste; AI explores options and implements quickly. `design-reviewer` is a read-only subagent that evaluates only the brief and screenshots, never implementation code.

### mattpocock/skills Engineering Disciplines (ADR-0034)

Analysis of [mattpocock/skills](https://github.com/mattpocock/skills) at commit `6634aff` led to strengthening existing skills and adding two new skills without duplicating names:

- **Grilling/domain**: `brainstorming` works a design tree in rounds over the frontier with recommended answers (facts are the agent's job, decisions the user's); `domain-modeling` adopts `GLOSSARY.md`/`GLOSSARY-MAP.md` format rules and a three-part ADR bar.
- **Spec/plan/implementation**: `spec-driven-development` adds user stories/test seams/testing decisions; `writing-plans` and `incremental-implementation` add tracer-bullet slices, blocking edges/frontier and expand-contract wide refactors; `subagent-driven-development` emphasizes fresh context and context pointers.
- **Debugging/TDD**: `systematic-debugging` requires a tight red-capable feedback loop before hypotheses, minimises repro, ranks falsifiable hypotheses, instruments one variable and fixes at a correct regression seam; `test-driven-development` adds pre-agreed seams and rejects tautological/implementation-coupled/mock-drift/horizontal-slicing tests.
- **Review/codebase**: `requesting-code-review` runs parallel Standards (repo standards + Fowler smell baseline) and Spec subagents; new `codebase-design` defines deep modules/seams/adapters/leverage/locality with deepening surveys and design-it-twice; `code-simplification` applies the deletion test.
- **Prototype/docs/retro**: new `prototype` covers shareable HTML logic demos and switchable UI variants; `writing-skills`/`context-engineering` adopt context pointers, context vs cognitive load, completion criteria, leading words, pruning and phase boundaries; `handoff`, `finishing-a-development-branch` (PR shape) and `lesson-review` (environment retro) are refreshed.
- **Excluded**: issue-tracker/triage/wayfinder/wizard/teach/software-factory/plugin implementations need external tracker/harness integrations or broader scope; no upstream scripts/text are bundled. Attribution stays in `packs/NOTICE.md`.

### Deliberately Excluded From Default Built-ins

- **Tool/vendor-specific skill families**: Xmake (60+), Qt/QML (ms_rtc), NocoBase (15), industrial reference packs (Beckhoff/CODESYS/ignition etc.), `archify`, `ui-ux-pro-max`, marketplace/consumer skills. They are valuable in their domain but too specific/heavy for a generic kit default; projects or future optional packs can add them.
- **External-CLI-dependent workflows**: OpenSpec skills require the OpenSpec CLI; not bundled by default. A project can adopt them locally or in a future optional pack.
- **Large role/persona catalogs**: agency-agents/VoltAgent/wshobson catalogs (hundreds of agents) would blow context budgets and overlap; built-ins provide a focused role set and teams, while projects can add specialist roles locally.
- **Unreviewed scripts or prompts**: no third-party executable code or prompts were copied. `packs/` remains Markdown/JSON only with no network or runtime dependencies.
- **Memory engines and heavy frameworks**: Basic Memory, ReMe/MemoryScope, Mem0, Graphiti, Cognee, Letta and similar services are not bundled as presets. Memory remains cold `.agents/memorys/*.md`; `targets.json.memory` selects a user-installed external MCP backend (`basic-memory` default / `reme`) or offline `sqlite-fts5`/`markdown`, see [10-memory-architecture.md](10-memory-architecture.md) (ADR-0026/ADR-0027).

## 4. Mapping to Consumers

- `.agents/` is the single authoring source for built-in rule/skill/role/team content (ADR-0029); `packs/` is the thin catalog/metadata/template layer, and `packs/targets/default.json` / `packs/mcp/servers.json` remain the defaults for `init`.
- Projects select pack names in `.agents/targets.json` (`"packs": ["rules/common", "rules/rust", "skills/systematic-debugging", ...]`) and place selected content under `.agents/` (`rules/`, `skills/`, `agents/`, `teams/`, `memorys/`).
- **Implementation status**: preset content is single-sourced under `.agents/` in the AgentsKit repository (ADR-0029/ADR-0030) and assembled into logical embedded `packs/` assets; `agents-kit packs install <profile|pack-id...>` materializes selected packs into consumer `.agents/` (conflict-safe, updates `targets.json.packs` and `kit.lock` pack ledger, honors `forbidden_paths`; ADR-0019/ADR-0021/ADR-0030); `sync`/`check` render and drift-check OpenCode/CodeBuddy/Qoder adapters and root AGENTS marker regions; stale outputs require `sync --prune`. `upgrade` plans/applies pack/version upgrades and mapped `lock.files` template targets and writes opt-in `.rej` candidates (ADR-0039; unknown `lock.files` paths fail closed; matching known templates are recorded by `packs install`); remote shared packs remain roadmap items.
- **Single-source authoring (ADR-0029)**: built-in rule/skill/role/team content lives once under `.agents/`; `packs/` is a thin catalog/profiles/templates/metadata layer and release builds assemble the complete logical `packs/` asset tree from `.agents/` per `packs/index.json`. The catalog table links below point to the thin category READMEs; content files are under `.agents/{rules,skills,agents,teams}/`.
- **Phase two (2026-12-21 adjudication, ADR-0018)**: core grew to 105 rules, 44 skills (45 after ADR-0022, 46 after ADR-0026), 26 roles and 10 teams; roles gained output/stop/when-not-to-use contracts; teams gained stop/round/handoff/deliverable metadata; `packs/index.json` + profiles provide machine-readable selection metadata; `packs/optional/` provides a reviewed non-default namespace; `tests/test_presets.py` now enforces description budgets, similarity, contracts, index/profile consistency and optional isolation; `packs/EVALUATION.md` documents offline trigger/behaviour evaluation.
- Skills and rules are instructions, never permission to bypass project constraints, gates or owner approval. Teams are declarative; hosts may render them as orchestration instructions once adapters support it.

## 5. Sources and Evidence

- Local survey commands: filesystem inventory of `~/.agents`, `~/.codebuddy`, `~/.workbuddy`, `~/.qoder-cn`, `~/.cache/opencode` and workspace `.agents/` trees on 2026-12-21.
- Community references: Superpowers (`https://github.com/obra/superpowers`), Anthropic Agent Skills (`https://github.com/anthropics/skills`), addyosmani/agent-skills (`https://github.com/addyosmani/agent-skills`), mattpocock/skills (`https://github.com/mattpocock/skills`, analyzed at commit `6634aff` on 2026-12-22), EveryInc/compound-engineering-plugin (`https://github.com/EveryInc/compound-engineering-plugin`), agency-agents (`https://github.com/msitarzewski/agency-agents`), wshobson/agents (`https://github.com/wshobson/agents`), VoltAgent/awesome-claude-code-subagents (`https://github.com/VoltAgent/awesome-claude-code-subagents`), Trail of Bits skills (`https://github.com/trailofbits/skills`).
- Preset inventory/attribution: [`packs/README.md`](../packs/README.md), [`packs/NOTICE.md`](../packs/NOTICE.md).
