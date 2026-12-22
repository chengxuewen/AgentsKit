# Architecture Decision Records

English | [简体中文](../zh-CN/adr/README.md)

| ADR | Status | Decision |
|---|---|---|
| [0001](0001-narrow-scope-agents-kit.md) | Accepted | Do not launch full AgentOutrigger; converge on AgentsKit CLI |
| [0002](0002-python-stdlib-cli.md) | Accepted | Implement CLI with Python 3.8+ stdlib; no Rust/TUI |
| [0003](0003-keep-dot-agents-source-of-truth.md) | Accepted | Keep `.agents/` single source; no `.outrigger/` |
| [0004](0004-distribution-and-dev-override.md) | Accepted | Immutable artifacts + explicit dev override + forbid dev in CI |
| [0005](0005-localization-default-english.md) | Accepted | Localization: English default, Simplified Chinese switchable |
| [0006](0006-commit-conventions-and-self-governance.md) | Accepted | Commit conventions enforced by hooks + repository self-governance `.agents/` |
| [0007](0007-opencode-mcp-format-compatibility.md) | Accepted | Dual OpenCode MCP V1/V2 support with `auto`/explicit profile and fail-closed JSONC handling |
| [0008](0008-safe-mcp-migration-on-sync.md) | Accepted | Fail-closed sync on unmanaged MCP entries + explicit import; `sync --force` only override |
| [0009](0009-offline-fail-closed-mcp-launcher.md) | Accepted (amended by ADR-0031) | Offline fail-closed launcher preflight by default; explicit opt-in for fetch/install behavior (superseded by ADR-0031 default fetch + offline opt-out) |
| [0010](0010-launcher-catalog-snapshot-separation.md) | Accepted | Generic launcher core + generated catalog snapshot, both managed and drift-checked by `sync`/`check` |
| [0011](0011-cross-platform-launcher-semantic-consistency.md) | Accepted | POSIX/Windows launcher wrapper semantic equivalence in check + non-failing platform warning to run `sync` |
| [0012](0012-packaging-resource-embedding.md) | Accepted | Keep top-level `packs/`/`templates/` authoring source; embed at build time; unified resource loader + parity test |
| [0013](0013-explicit-cli-error-for-unimplemented-flags.md) | Accepted | Unimplemented CLI flags (`--staged`/`--worktrees`/`--nested`/`--with-hooks`/`-v` until implemented) fail explicitly with exit 2 |
| [0014](0014-mcp-local-read-boundary-and-leak-scan.md) | Accepted | `.agents/mcp.local.json` read at launcher runtime + read-only leak scan in `check`; other commands never read it |
| [0015](0015-ci-authoritative-quality-gates.md) | Accepted | CI multi-OS/Python matrix + commit-range lint is final authority; lightweight stdlib local hooks stay optional; staged check once available |
| [0016](0016-self-governance-non-mcp-transition.md) | Accepted | v0.2 manual AGENTS markers + lightweight self-governance validation; v0.3 full non-MCP RenderPlan rendering/drift |
| [0017](0017-built-in-preset-library.md) | Accepted | Curated built-in preset library: layered rules, workflow/engineering/governance skills, expert roles, declarative teams, memory templates, provenance and validation |
| [0018](0018-preset-expansion-phase-two.md) | Accepted | Preset phase two: 12 more skills, expanded rules/languages, role output/stop contracts, team metadata + 3 teams, index/profiles, optional namespace and quality gates |
| [0019](0019-packs-install-and-multihost-adapters.md) | Accepted | `packs install` source materialization with lock/conflict policy; default `sync`/`check` rendering for OpenCode/CodeBuddy/Qoder adapters, delivery modes and read-only permission downgrade |
| [0020](0020-multi-workspace-manifest.md) | Accepted | Explicit `.agents/workspace.json` central manifest; root-owned aggregated generated layer; local-wins precedence, read-only ancestor memory, fail-closed workspace commands |
| [0021](0021-post-review-hardening.md) | Accepted (non-owner items; LICENSE resolved as MIT by ADR-0023) | Post-review hardening: stale output detection/`--prune`, host contracts (OpenCode v2/CodeBuddy `.md` paths), symlink/write containment, workspace parity, pack ledger drift, binary/executable assets, generated AGENTS markers, strict config/frontmatter, JSON errors, cache checksum |
| [0022](0022-adjudication-walkthrough-and-repo-audit-skills.md) | Accepted (owner-directed) | Add `adjudication-walkthrough` governance skill (core 45 skills) and dogfood `doc-audit`/`repo-audit`/`adjudication-walkthrough` in this repository |
| [0023](0023-mit-license-adoption.md) | Accepted (owner decision) | Adopt personal MIT License (`Copyright (c) 2026 chengxuewen`), update package metadata/docs/notices |
| [0024](0024-self-hosting-pack-bootstrap.md) | Accepted (owner-directed; amended by ADR-0028) | Self-hosting pack bootstrap: `packs install --adopt` records explicit local overrides, installs missing pack files, and repo tracks `.agents/kit.lock` |
| [0025](0025-repo-audit-hardening.md) | Accepted (owner-directed) | Repo-audit hardening: conservative prune, binary/executable pack materialization, init rule-pack materialization, status pack summary, dry-run wording |
| [0026](0026-memory-architecture.md) | Accepted (owner-adjudicated; amended by ADR-0027) | Layered memory: cold Markdown canonical, core zero memory engine, optional standalone FTS5 sidecar with staging proposals, external MCP recipes |
| [0027](0027-minimal-memory-backend-integration.md) | Accepted (owner-directed; amends ADR-0026) | Minimal memory backend integration: `targets.json` memory backend, `init --memory`, derived MCP entry + tiny router, default Basic Memory, switchable via config + sync, no memory subcommand tree |
| [0028](0028-self-hosted-pack-freshness-and-declared-refresh.md) | Accepted (owner-directed; amends ADR-0024; amended by ADR-0029) | Self-hosted pack lifecycle: `PACK_SOURCE_UPDATED` freshness warnings, `packs install --declared`, read-only `status.lock.packs_health`, override upstream diffs via `--dry-run --diff`, local project rules under `rules/agentskit/` with zero overrides |
| [0029](0029-single-source-preset-authoring-under-dot-agents.md) | Accepted (owner-directed; amends ADR-0028) | Single-source preset authoring: `.agents/` holds all rule/skill/agent/team content (including full built-in capability profile); `packs/` is thin catalog/profiles/templates/metadata; release builds assemble logical embedded `packs/` assets from `.agents/` |
| [0030](0030-audit-remediation-asset-and-path-hardening.md) | Accepted (owner-directed; audit remediation) | Asset integrity + path containment hardening: recursive skill assets/fail-closed assembly/sdist assets/mode parity, index-gated checkout mapping, guard/lock/link containment, forbidden_paths for packs, `source_unavailable` health, sidecar stale-lock recovery |
| [0031](0031-mcp-launcher-default-fetch-with-offline-opt-out.md) | Accepted (owner-adjudicated D-01 option A; amends ADR-0009) | MCP launcher default fetch for pinned npm/pixi built-ins with `allow_fetch` config + `AGENTS_KIT_MCP_OFFLINE` offline opt-out, `fetch=allowed/disabled` visibility and offline preflight |
| [0032](0032-solo-product-delivery-workflow-presets.md) | Accepted (owner-requested preset refinement; extends ADR-0018 profiles) | Solo product-delivery workflow: strengthen six canonical skills, document aliases, route the six-phase pipeline in skill-router/feature-delivery-team and add `product-delivery` profile |
| [0033](0033-anti-ai-template-visual-design-workflow.md) | Accepted (owner-requested preset refinement; extends ADR-0032) | Anti-AI-template visual design loop: explore/define/deliver in frontend-design/web rules/ui-design-team, screenshot-only scored `design-reviewer` role, human-owned taste and subtractive polish |
| [0034](0034-mattpocock-skills-engineering-disciplines-port.md) | Accepted (owner-requested research; source commit 6634aff) | Port mattpocock/skills engineering disciplines into existing skills; add `codebase-design` and `prototype`; grilling/debug loop/two-axis review/writing-for-agents; 48 skills |
| [0035](0035-external-ecosystem-scan-workflow.md) | Accepted (owner-requested periodic self-improvement feature) | External ecosystem scan: deterministic stdlib report script + watchlist + wrappers; `ecosystem-scan` skill workflow; no core CLI/daemon/network; periodic external scheduling |
| [0036](0036-ecosystem-scan-adoption-batch-1.md) | Accepted (owner approved scan results: "采纳。ok") | Adopt MIT low-risk concepts into existing skills (evidence path, step-back, anti-anchoring, diagnosis evidence, docs-site model, isolated artifact smoke, fidelity passes/estimates, questionnaire/re-pitch, simplification scope); reject oh-my-openagent/risky/tool-specific items |
| [0037](0037-layered-workflow-entry-skills.md) | Accepted (owner approved layered hybrid model) | Layered workflow entry skills: 8 thin `tier: workflow` entries orchestrating 48 specialist skills on demand; `requires` metadata + index mirror + pack/profile closure; workflow-first generated index and CLI help; 56 skills |

New ADRs use `NNNN-title.md` with: Status, Context, Decision, Consequences.
