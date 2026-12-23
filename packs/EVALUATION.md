# Preset Evaluation and Quality Guidance

This document describes how to evaluate skills/agents/teams in this repository without adding network calls or LLM dependencies to CI. The static gates in `tests/test_presets.py` cover structure, references, permissions, budgets and consistency; behavioural evaluation is a separate, human-in-the-loop or external-harness activity.

## What Static Tests Check

- Skill frontmatter (`name` unique/lowercase-hyphen, `description` non-empty <=1024 chars, optional `tier`/`requires` validation) and non-empty bodies; workflow entry metadata, two-layer rules, index mirror and profile dependency closure.
- Rule pack layout, `paths:` metadata for language rules and links to `common/`.
- Agent role frontmatter, existing skill references, `read_only: true` roles denying edit/write/shell tools.
- Team frontmatter (lead/members/skills references, metadata fields, unique names).
- Description character budgets for skills/agents/teams, duplicate description detection, no scripts/secrets in default preset folders.
- `packs/index.json` and `packs/profiles/*.json` consistency with actual files; optional packs excluded from default index/profiles.
- Catalog documentation lists every built-in skill/role/team.

## Offline Trigger and Behaviour Eval (Recommended when editing a skill)

1. Pick 5-20 realistic prompts for the skill: about half should trigger it (including indirect wording), half should **not** trigger it but share nearby keywords (near-misses). Save them as a local table or JSON (not required in CI).
2. For each prompt, run a fresh agent session with only the relevant skill available (or compare with/without the skill) under fixed model/tools/budget.
3. Record: did it trigger? did it follow the intended steps/tools? was the outcome correct? command count/token cost? any harmful/over-broad behavior?
4. Revise the description (trigger accuracy) or body (process/verification) one hypothesis at a time and re-run. Remove instructions that add noise or false triggers.
5. For behavior changes, verify verification commands are run and the agent reports evidence rather than claiming success.

## Periodic Curation Cadence

Per ADR-0044, review the built-in preset library before each minor release (or at least quarterly):

1. Run the offline gates (`python3 -m unittest discover -s tests`) and read the latest ecosystem-scan report.
2. Review counts and overlap: skill triggers/descriptions, workflow `requires`, role/team references, duplicate or stale rules, and rules/skills that no profile uses.
3. Prefer extending/merging existing entries or moving domain material to `packs/optional/`; remove low-value entries with an owner-approved ADR when removal is breaking. Keep the default core small and curated.
4. Record notable additions/removals in `CHANGELOG.md`, [ROADMAP.md](../ROADMAP.md) and `.agents/memorys/backlog.md`; do not treat catalog growth as a success metric by itself.

## Budgets and Anti-Patterns

- Skill descriptions are loaded for every available skill; keep them specific and concise (target ~200-350 chars, hard max 1024). Keep `SKILL.md` focused (well under 500 lines; current built-ins are much shorter).
- Avoid duplicate skills with overlapping triggers; prefer extending an existing skill or documenting boundaries in `.agents/rules/common/skill-guide.md`. Prefer a thin workflow entry (`tier: workflow`) for recurring multi-specialist intents; eval that it shows the phase plan and loads required specialists only when phases start, rather than duplicating specialist content or relying on hidden recursive calls.
- Subagent role descriptions should state both when to delegate and what the role returns; teams are for debate/cross-perspective work, not routine sweeps (prefer skills/subagents).
- Keep default core curated; put domain/third-party material in `packs/optional/` with license/security notes.
- Use scripts for deterministic mechanical tasks only when necessary; default presets are Markdown/JSON only.

## Suggested Local/Eval Harness

Any external eval runner (e.g. a local script using your agent CLI or a hosted evaluation tool) should treat prompts, traces and scores as private test artifacts. CI keeps running only the offline static suite (`python3 -m unittest discover -s tests`), `agents-kit check`, and documentation links.
