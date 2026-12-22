---
name: context-engineering
description: "Use when working in a multi-language or multi-module repository, or when rules/skills from many packs could apply, or when deciding whether to continue/clear/handoff/subagent/compact between phases. Maps task and changed files to minimal relevant rules, skills and memory context and manages context load versus cognitive load."
---

# Context Engineering

Feed the agent the right rules/skills for the task and files at hand; do not load everything. Keep always-loaded context lean and point to deeper material only when its trigger branch fires.

## Process

1. **Map scope**: identify languages, layers, build tools and boundaries touched by the task.
2. **Select context**:
   - relevant `.agents/rules/common/*` plus language/domain rule pack(s) matching changed file globs;
   - skills matching the task phase (design/debug/test/review/security/perf/UI);
   - relevant `.agents/memorys/` entries (decisions/pitfalls/conventions), `GLOSSARY.md`/ADRs and repo docs.
3. **Skip irrelevant packs**; note what was loaded so reasoning is auditable.
4. **Read pointers before full files**: context pointers (AGENTS lines, skill descriptions, doc links) should front-load leading words and encode trigger branches. Read file globs/headers first; use progressive disclosure of skill references. Prefer co-located reference; avoid sprawl and duplicated meanings.
5. **Check boundaries**: across FFI/wire/process boundaries verify both sides' conventions and contracts; do not assume types cross safely.
6. **Update routing** when new modules/languages/skills appear: keep rule references, `AGENTS.md` index and targets in sync. Prune stale/no-op instructions rather than layering more text.

## Phase Boundaries (Session Hygiene)

At a phase boundary (e.g. grilling -> implementation -> QA), decide in this order; the first yes wins:

1. **Continue** — next phase needs this phase as primary source, or enough smart-zone context remains; costs nothing/loses nothing. Rule this out first.
2. **Clear/compact boundary** — context is irrelevant -> clear; same harness/directory but relevant -> compact with an instruction about what comes next. Compacting turns primary source into lossy secondary; do not compact mid-phase.
3. **Handoff** — work must travel to a new harness/directory/colleague, or fork a side task mid-phase; write a portable file (`handoff`).
4. **Subagent** — task is tightly scoped and AFK; send to a fresh context window and keep this session untouched.
5. **Compact** — last default for relevant, in-session work where you must stay in loop.

Do not start with compact/clear: clearing relevant context loses the *why*, and compacting too early yields a confident summary that flattened decisions. Use the smart zone (~150k tokens) as a practical signal, not a hard law.

## Multi-Language Checklist

- [ ] File scope mapped; language-specific rules selected
- [ ] Cross-boundary contracts/versioning checked (`api-interface-design`)
- [ ] Per-module checks run, not only whole-repo build
- [ ] Platform-specific constraints checked (OS, native deps, browsers)
- [ ] Memory pitfalls/decisions consulted and updated after surprises

## Context Budget

Keep instruction files concise; avoid pasting huge docs into agent instructions. Keep skills under ~300 lines and move details to references loaded on demand. Summarize long sessions into memory/plans only when they must outlive context; do not duplicate artifacts referenced by pointer.
