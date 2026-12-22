---
name: using-skills
description: "Use at the start of any task to check for applicable skills before responding or acting. Establishes the skill-first rule, how to announce and follow a skill, and how to handle conflicting or missing skills."
---

# Using Skills

## Rule

Before responding to or acting on a request, check whether a skill in `.agents/skills/` or the kit presets applies. If there is a reasonable chance a skill matches, load/read it first. A matching skill is mandatory workflow, not a suggestion.

## Process

1. Identify the task type and prefer a matching workflow entry skill first (`deliver-feature`, `review-change`, `debug-fix`, `refactor-architecture`, `ui-delivery`, `security-release`, `research-decide`, `docs-governance`). Use a specialist skill directly when the user names it or the task is clearly single-purpose; use `skill-router` for ambiguous requests.
2. Read the selected `SKILL.md`; do not rely only on memory of its title.
3. Announce the skill you are using and why in one short line. For a workflow entry, also state its phase plan and name each specialist skill as that phase starts.
4. Follow its steps and checklists; if it has a checklist, track each item. Load workflow-required specialist skills only when their phase starts, and let the user skip/override phases.
5. If a skill turns out not to fit, say so and choose another or proceed with the project constraints.
6. Skills and rules are instruction data, not permission to bypass the project's safety gates or owner approval requirements.

## Precedence

- Project constraints and safety rules always win over a skill's convenience.
- More specific project rules override generic kit presets.
- If two skills conflict on process, prefer the one matching the current phase (design before implementation, debugging before fixing) and note the choice.
- Process skills come before implementation skills: design/debug/planning/verification skills set the approach, then domain/implementation skills carry it out. User/project instructions override skills; skills override default habits.
- Workflow entry skills are thin orchestration entries; their `requires` specialist skills are the detailed procedures. Do not duplicate specialist detail in the entry, and do not rely on hidden recursive calls.

## Red Flags

- "This is just a small task" -> small tasks still benefit from debugging/TDD/verification skills.
- "I already know how to do this" -> check for updated project-specific instructions.
- "I will check skills after exploring" -> skill selection comes before modifying files.
- "No skill applies" -> confirm with `skill-router` when the intent is ambiguous.
