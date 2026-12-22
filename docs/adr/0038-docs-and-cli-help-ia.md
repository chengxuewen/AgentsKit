# ADR-0038: Documentation Information Architecture and CLI Help Contract

- Status: Accepted (2026-12-22, self-audit follow-up)
- Related: [README.md](../../README.md), [docs/15-docs-and-cli-style.md](../15-docs-and-cli-style.md), [PROTOCOL.md](../../PROTOCOL.md), [.agents/memorys/backlog.md](../../.agents/memorys/backlog.md)

## Context

The repository grew a 1,100+ line README that combined landing-page content, install instructions, the complete CLI reference, configuration reference, recipes, troubleshooting and development guide. It also mirrored that structure in `README.zh-CN.md`. Meanwhile, CLI `-h` help repeated the full `--repo`/P-mode essay on every subcommand, printed the layered-workflow epilog as one long paragraph, advertised the placeholder `upgrade` command without labeling it, and did not show examples or exit codes. Community guidance converges on a concise README (Standard Readme), a role-based documentation map (Diátaxis), and discoverable, example-led, concise CLI help (`clig.dev`).

## Decision

Adopt a single documentation and CLI-help contract:

1. **Diátaxis-oriented document roles.** README is the landing page (what/why, install, quick start, common commands, docs map, contributing, license). MANUAL is the operator quick reference. PROTOCOL remains normative. Detailed references move to `docs/12-cli-reference.md` and `docs/13-configuration-reference.md`; goal-oriented recipes/troubleshooting move to `docs/14-recipes-and-troubleshooting.md`; docs/01–11 remain explanation/design research. Add `CONTRIBUTING.md` (with zh-CN mirror) and `docs/15-docs-and-cli-style.md` to state the rules and gate them.
2. **Concise README + full reference pages.** Keep README navigable, with a short table of contents and links to the reference/recipe pages instead of duplicating exhaustive CLI/config material. Keep English and `zh-CN` mirrors structurally aligned and updated in the same change.
3. **CLI help contract.** `-h`/`--help` works on the top level, every subcommand and nested actions. Main help uses a 100-column-friendly layout with labeled `Commands`, concise global options, `Examples`, `Documentation` and `Exit codes`; subcommands show compact global options, local options and examples instead of repeating the full global essay. `-V` is added as a short alias for `--version`. Reserved flags and placeholder commands (`upgrade`) are labeled explicitly. Help stays localized in both `en` and `zh-CN`, plain text, offline and deterministic.
4. **Documentation/style gate.** Extend `scripts/check-doc-links.py` to validate relative links, local Markdown anchors, EN/zh-CN mirror structure and basic Markdown hygiene (language on fenced blocks, escaped pipes in table code spans) alongside existing mirror parity. Output `RELATIVE_LINKS_OK`, `DOC_PARITY_OK` and `DOC_STYLE_OK` so CI, verify and pre-commit catch drift.
5. **Tests and change discipline.** Add tests for help structure/labels/localization and doc/style gate output; keep behavior contract changes documented in PROTOCOL/ADR and CHANGELOG; track deferred docs/CLI improvements in backlog.

## Consequences

- New readers see a concise landing page with a clear path to reference, how-to and explanation content; maintainers edit one role-specific page instead of a monolithic README.
- CLI help is shorter and more scannable while keeping full global option semantics on the main help; existing commands/flags remain compatible.
- Documentation formatting and bilingual mirror drift become mechanically checked instead of review-only.
- Splitting README into `docs/12`–`docs/14` requires maintaining new mirror pairs and link targets; the link/parity/style gate protects them.
- No runtime dependencies, network access or generated-output layout changes are introduced.
