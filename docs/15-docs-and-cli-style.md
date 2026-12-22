# 15 · Documentation and CLI Style

English | [简体中文](zh-CN/15-docs-and-cli-style.md)

This page defines how AgentsKit documentation, manuals and CLI help are organized and formatted. It is grounded in widely adopted community guidance: [Diátaxis](https://diataxis.fr/) for documentation structure, the [Command Line Interface Guidelines](https://clig.dev/) for CLI behavior, [Standard Readme](https://github.com/RichardLitt/standard-readme) for the repository landing page, [Keep a Changelog](https://keepachangelog.com/) and [Conventional Commits](https://www.conventionalcommits.org/).

## 1. Document roles (Diátaxis)

| Document | Role | Audience need |
|---|---|---|
| [README.md](../README.md) / [README.zh-CN.md](../README.zh-CN.md) | Landing page: what/why, install, quick start, common commands, docs map, contributing, license | Discover the project and get running fast |
| [MANUAL.md](../MANUAL.md) / [MANUAL.zh-CN.md](../MANUAL.zh-CN.md) | Operator quick reference and handbook | Day-to-day commands and workflows |
| [PROTOCOL.md](../PROTOCOL.md) / [PROTOCOL.zh-CN.md](../PROTOCOL.zh-CN.md) | Normative protocol and data contracts (authoritative) | Exact compatibility and schema rules |
| [docs/12-cli-reference.md](12-cli-reference.md) | CLI command, option, exit-code and JSON reference | Look up an exact flag or output shape |
| [docs/13-configuration-reference.md](13-configuration-reference.md) | MCP, targets and lock configuration reference | Look up a config field or generated file |
| [docs/14-recipes-and-troubleshooting.md](14-recipes-and-troubleshooting.md) | Goal-oriented recipes and failure fixes | Accomplish a task or recover from an error |
| [docs/01-positioning.md](01-positioning.md) through [docs/11-workflow-layering.md](11-workflow-layering.md) | Explanation, architecture, research and design context | Understand why the toolkit works this way |
| [docs/adr/](adr/) | Architecture Decision Records | Durable decisions, alternatives and consequences |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | Contribution workflow and reviewer expectations | Change the repository safely |
| [CHANGELOG.md](../CHANGELOG.md) | User-visible changes by release (Keep a Changelog style) | See what changed |

Keep each page in one role: a tutorial should not turn into a flag reference; reference pages should not contain a full tutorial; decisions belong in ADRs rather than repeated prose.

## 2. README and manual rules

- Start with the title, language switch and a short description under 120 characters; state the current version and clearly label unimplemented features.
- Keep a table of contents for long pages; every `##` section is listed. Put install/quick start before exhaustive reference.
- Do not duplicate the full CLI/config reference in README; link to the reference pages instead. README answers "what is it, how do I install it, what do I run first".
- Manuals use copyable commands that match current behavior; mark planned/reserved flags as reserved (exit 2 today) or put them in a clearly marked roadmap section.
- Keep generated/kit-managed files explicitly labeled; never tell readers to hand-edit generated output.

## 3. Language and link rules

- English is primary; every user-facing doc has a `zh-CN` mirror with the same section structure (headings, code fences and table rows). Update both in the same change.
- Start every paired document with a language switcher, and link to the mirrored language version rather than mixing languages.
- Use relative Markdown links; verify file targets and in-page `#anchors`. Avoid bare URLs where a link label helps scanning.
- Keep directory links stable; move content with redirects/updated links rather than leaving stale references.
- `scripts/check-doc-links.py` is the gate for relative links, anchor targets, mirror structure and basic Markdown hygiene (`RELATIVE_LINKS_OK`, `DOC_PARITY_OK`, `DOC_STYLE_OK`).

## 4. Markdown formatting rules

- Fenced code blocks always declare a language (`bash`, `json`, `python`, `text`, ...); use `text` for command output, trees and diagrams.
- Escape pipes inside inline code in tables (`\|`) so tables render with the intended columns.
- Use ATX headings (`#`, `##`, `###`) with one top-level `#` per page; do not skip heading levels for visual emphasis.
- Keep one blank line around headings, lists, tables and fenced blocks; avoid trailing whitespace.
- Prefer concise tables for option/config lookup and short bullet lists for rules; avoid multi-paragraph cells.
- Use stable identifiers in backticks (`AGENTS_KIT_DEV`, `--repo`, `.agents/targets.json`) and keep JSON examples valid.

## 5. CLI help contract

Community CLI guidance (clig.dev) favors human-first, discoverable, predictable help. AgentsKit keeps its CLI in stdlib `argparse` and follows these rules:

- `-h` / `--help` must work on the top-level command, every subcommand and every nested action; `--version` (and `-V`) prints `agents-kit <version>` and exits 0.
- Main help starts with a one-line description, then lists commands labeled `Commands`/`命令`, then concise global options. It ends with an `Examples` / `Workflows` / `Documentation` / `Exit codes` block wrapped for ~100 columns and never depends on network access.
- Subcommand/action help shows only the compact global option text plus its own options and a short `Examples` block; it must not repeat the full global-option essay on every command.
- Reserved or placeholder options/commands are labeled as such in help (`reserved (not implemented)`, `not implemented yet`); help never presents a placeholder as working.
- Help is localized (`en` default, `zh-CN` via `--lang`/`AGENTS_KIT_LANG`); new strings live in `agents_kit/i18n.py` in both catalogs and are covered by key/placeholder parity tests.
- Primary output goes to stdout; warnings, diagnostics and errors go to stderr. `--json` writes one deterministic JSON document to stdout (fatal errors too), with stable English keys across locales.
- Exit codes are part of the contract: `0` success/clean, `1` findings/conflicts for check/packs/workspace validation, `2` usage/config/guard/unimplemented-command errors. No silent no-op flags.
- Plain text output is the default and must not require color/ANSI escapes; commands never prompt interactively.

## 6. Change checklist

- Does the page keep its Diátaxis role and avoid duplicating another page?
- Are English and zh-CN mirrors structurally aligned and links/anchors valid?
- Are code fences labeled and tables free of unescaped pipes?
- Does `agents-kit -h` / `<command> -h` stay concise, show examples and label placeholders/reserved flags?
- Did you add/update i18n strings in both locales, tests for help/behavior, and CHANGELOG/ADR/memory when behavior or policy changed?
