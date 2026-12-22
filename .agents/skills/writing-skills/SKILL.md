---
name: writing-skills
description: "Use when creating, editing or reviewing an agent skill or any agent-consumed document (AGENTS.md, rules, pointers). Applies context pointers, context vs cognitive load, progressive disclosure, completion criteria, leading words, positive framing, pruning and realistic trigger testing before deployment."
---

# Writing Skills and Agent Documents

A skill/document for agents is a reusable workflow/reference that helps an agent do a specific task consistently. It is not a session narrative. Packaging differs (skill vs AGENTS line vs doc), writing levers are shared.

## Structure

```text
skill-name/
  SKILL.md          # required: YAML frontmatter + concise instructions
  references/       # optional: detailed docs loaded on demand
  scripts/          # optional: deterministic helpers
  assets/           # optional: templates/data
```

Frontmatter requires:
- `name`: lowercase letters, digits, hyphens; max 64 chars; match directory name.
- `description`: non-empty, max 1024 chars; third person; state **what** the skill does and **when** to use it, including trigger words/branches. This is the only text agents see before deciding to load the skill.

## Core Levers

- **Context pointer**: a line in `AGENTS.md`/skill description naming out-of-context material and the branches that should trigger reaching it. Front-load the leading word; one trigger per distinct branch; cut identity the body already carries. Weak wording is a variance bug: sharpen first, inline only if that fails.
- **Two loads**: every always-loaded line costs **context load** (tokens/attention every turn); missing docs cost **cognitive load** on the human. Keep descriptions/AGENTS lines lean; spend human memory on judgement-heavy docs, prune routine lookups (environment is a source of truth too).
- **Information hierarchy**: steps (ordered actions) first; in-file reference on demand; push branch-specific detail behind pointers (progressive disclosure). Keep related definition/rules/caveats **co-located**; avoid sprawl and scattering one meaning.
- **Completion criteria**: every step ends with a clear, checkable done condition and enough demand (e.g. "every modified model accounted for"). Vague bounds invite premature completion; if irreducibly fuzzy and rushing recurs, split by sequence/context boundary.
- **Leading words**: compact pretrained concepts (_tight loop_, _tracer bullet_, _deep module_, _seam_, _frontier_) repeated as tokens anchor behavior with fewer tokens. Define coined words; prefer existing words first.
- **Positive framing**: prompt the target behavior; negation ("don't...") can drag the forbidden behavior into attention. Keep prohibitions only as hard guardrails paired with the positive target.
- **Pruning**: one source of truth per meaning; no duplication, stale sediment or no-op sentences the model already follows; delete whole no-op sentences rather than trimming words.

## Examples and Anti-Anchoring

Examples/templates in context pull hard on generation: output tends to be a lightly reworded copy of the nearest sample. Treat examples as **evidence of intent**, not templates to copy. Before writing, name what examples share (intent, constraints, taste) and what is incidental (exact phrasing, length, topic, order); keep the former and let go of the latter. Check the result: if it could pass for a light edit of one example, go back to the principle and try again. Copy an example's exact form only when the user explicitly asks for that format.

## Authoring Rules

- Keep `SKILL.md` focused and under ~300 lines; move deep detail to one-level references and link them with relative paths.
- Add only what the agent does not already know: project conventions, non-obvious edge cases, exact commands, output formats.
- Use imperative, testable steps and checklists; include concrete examples and failure/stop conditions.
- Avoid duplicating rules that belong in `.agents/rules/`; link conceptually and keep the skill about *how*.
- Router skills stay small indexes over other skills; keep skill names/model routing consistent with project protocol. Do not introduce unsupported frontmatter fields just because another harness supports them.
- Never include secrets, machine-specific absolute paths or unreviewed external scripts. Keep default language English; translations are explicit locale files.

## Test Before Shipping

1. Define 2-3 realistic prompts that should trigger the skill and some near-misses that should not.
2. Run a baseline without the skill to see where agents fail or improvise.
3. Add the minimum instructions that fix those failures; re-test.
4. Check description triggers, links, frontmatter, line/character budgets and that referenced files exist.
5. Iterate on real usage; remove instructions that add noise or cause false triggers.

## Review Checklist

- [ ] Name/description valid, specific, trigger-rich; branches distinguishable
- [ ] Body concise, imperative, self-contained; leading words used consistently
- [ ] Completion criteria checkable/exhaustive; positive framing with minimal prohibitions
- [ ] References/scripts exist and are safe; progressive disclosure keeps top legible
- [ ] No secrets/hardcoded local paths; no duplicated rule or no-op
- [ ] Skill registered/listed where project expects (AGENTS index/registry/pack index/profiles)
