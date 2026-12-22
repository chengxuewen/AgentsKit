---
name: context-engineering
description: "Use when working in a multi-language or multi-module repository, or when rules/skills from many packs could apply. Maps the task and changed files to the minimal relevant rules, skills and memory context to reduce noise and stale guidance."
---

# Context Engineering

Feed the agent the right rules/skills for the task and files at hand; do not load everything.

## Process

1. **Map scope**: identify languages, layers, build tools and boundaries touched by the task.
2. **Select context**:
   - relevant `.agents/rules/common/*` plus the language/domain rule pack(s) matching changed file globs;
   - skills matching the task phase (design/debug/test/review/security/perf);
   - relevant `.agents/memorys/` entries (decisions/pitfalls/conventions) and repo docs/ADRs.
3. **Skip irrelevant packs**; note which were loaded so the reasoning is auditable.
4. **Read file globs/headers** before full files; prefer targeted search and progressive disclosure of skill references.
5. **Check boundaries**: across FFI/wire/process boundaries verify both sides' conventions and contracts; do not assume types cross safely.
6. **Update routing** when new modules/languages/skills appear: keep rule references, `AGENTS.md` index and targets in sync.

## Multi-Language Checklist

- [ ] File scope mapped; language-specific rules selected
- [ ] Cross-boundary contracts/versioning checked (`api-interface-design`)
- [ ] Per-module checks run, not only whole-repo build
- [ ] Platform-specific constraints checked (OS, native deps, browsers)
- [ ] Memory pitfalls/decisions consulted and updated after surprises

## Context Budget

Keep instruction files concise; avoid pasting huge docs into agent instructions. Keep skills under ~500 lines and move details to references loaded on demand. Summarize long sessions into memory/plans so later turns do not depend on exhausted context.
