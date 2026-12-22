# ADR-0035: External Ecosystem Scan Workflow

- Status: Accepted (2026-12-22, owner-requested feature for periodic self-improvement)
- Related: [ADR-0017](0017-built-in-preset-library.md), [ADR-0034](0034-mattpocock-skills-engineering-disciplines-port.md), [docs/06-dev-workflow.md](../06-dev-workflow.md), [packs/optional/README.md](../../packs/optional/README.md)

## Context

The repository needs a repeatable, **one-click and periodic** way to analyze external skill/agent repositories (such as `mattpocock/skills`, `code-yeongyu/oh-my-openagent`, `alvinunreal/oh-my-opencode-slim`, `obra/superpowers`, and future watchlist entries) and feed verified improvements back into AgentsKit.

A pure skill prompt is flexible but non-deterministic and cannot reliably inventory repositories, classify overlap or scan for risky patterns. `repo-audit` audits this repository, not external repos. A core CLI command or daemon would bloat `agents_kit`, break the offline/read-only guarantees of `check`/`status`/`doctor`, and require network/state management in core.

## Decision

1. **Deterministic helper script**: add stdlib-only `scripts/ecosystem_scan.py` with POSIX/Windows wrappers `scripts/ecosystem-scan.sh`/`.cmd` and watchlist `.agents/ecosystem-sources.json` (schema 1, initial four requested sources). It clones/fetches git URLs only explicitly into git-ignored `.cache/agents-kit/ecosystem-scan/repos/`, supports local paths and `--offline`, never executes fetched code, and writes JSON + Markdown reports (default `.cache/agents-kit/ecosystem-scan/latest.{json,md}`) with resolved revisions, license detection, plugin/manifest signals, skill/agent/team/rule/command/script/docs counts, skill quality/invocation stats, skill overlap classification (`new-candidate`/`near-overlap`/`alias`/`duplicate` via this repo's catalog and router aliases), security/prompt-injection pattern findings (path/line/scope, no quoted payload) and next-action recommendations. `--strict` exits 1 for failed sources/high-risk findings/license review for periodic alerting.
2. **Skill workflow owns judgment/adoption**: update `ecosystem-scan` skill to run the helper, triage untrusted report data, apply license/security gates, map candidates to existing canonical skills first, use `research`/`brainstorming`/`adjudication-walkthrough` for deep/owner decisions, implement via normal single-source/profile/lock/docs/ADR/tests workflow, verify with `verify.sh`/`check`, and use `repo-audit`/`doc-audit` for post-change internal audits. It never auto-applies external content or executes fetched scripts.
3. **Periodic execution outside core**: no daemon or scheduler is embedded in AgentsKit. Cron/CI/host automation invokes the wrapper/script (optionally `--strict`) on a schedule, then an agent session uses the `ecosystem-scan` skill to triage and implement approved improvements. Local paths and cached clones support offline runs.
4. **Safety/scope**: watchlist `ref` can pin branch/tag for reproducibility; cache is disposable; reports are heuristic inputs, not auto-trust; specialized/heavy third-party material goes to `packs/optional/` with metadata instead of default core. No new `agents_kit` CLI subcommand, core network access or third-party dependency.

## Consequences

- One command produces a reproducible baseline report across arbitrary skill/plugin repositories; periodic runs can detect new candidates, duplicate/alias shifts, license changes and risk regressions.
- Deterministic metrics are paired with human/agent semantic review (skill + optional deep research), avoiding blind import of untrusted prompts.
- The scan report and cache stay out of tracked files by default; users can copy/summarize reports where they want via normal docs/research conventions. False positives/negatives remain possible in heuristic risk/overlap classification and must be reviewed.
