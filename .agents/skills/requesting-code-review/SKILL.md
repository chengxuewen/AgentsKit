---
name: requesting-code-review
description: "Use after completing a task, feature or bug fix, and before merging or completing a branch. Runs a two-axis review of the diff since a fixed point — Standards (repo standards + Fowler smell baseline) and Spec (originating requirements) — via parallel fresh-context reviewers, and prepares a focused review brief."
---

# Requesting Code Review

Review early and between tasks so issues do not cascade. Use a **two-axis** review so one axis never masks the other: code can follow every standard yet implement the wrong thing, or satisfy the spec yet break project conventions.

## When

- After each plan task in `subagent-driven-development`; after any major feature/fix; before merge/complete; before refactoring (baseline) or when stuck.

## 1. Pin the Fixed Point

The user supplies the fixed point (commit SHA, branch, tag, `main`, `HEAD~5`). If absent, ask for it. Commands:
- `git diff --merge-base <fixed-point>` plus untracked files (`git ls-files --others --exclude-standard`)
- `git log <fixed-point>..HEAD --oneline`
Confirm the ref resolves (`git rev-parse`) and the diff is non-empty before dispatching reviewers; a bad ref/empty diff fails here, not inside subagents.

## 2. Identify Spec and Standards Sources

- **Spec source order**: issue references in commit messages (`#123`, `Closes #45`, GitLab `!67`) fetched via project tracker; a path passed by the user; spec files under `docs/`, `specs/`, `.scratch/` matching branch/feature; if none exists ask the user. If there is no spec, skip the Spec reviewer and report "no spec available".
- **Standards sources**: search repo for documented coding standards (`CODING_STANDARDS.md`, `CONTRIBUTING.md`, `.agents/rules/`, docs/ADRs). Always include the **smell baseline** below. Documented repo standards override the baseline; smells are always judgement calls, never hard violations. Skip anything tooling already enforces.

### Smell Baseline (Fowler, Refactoring ch.3)

1. **Mysterious Name** — name doesn't reveal what it does/holds -> rename; if no honest name, design is murky.
2. **Duplicated Code** — same logic shape in multiple hunks/files -> extract shared shape.
3. **Feature Envy** — method reaches into another object's data more than its own -> move method to data it envies.
4. **Data Clumps** — same fields/params travel together -> bundle into a type.
5. **Primitive Obsession** — primitive/string standing in for a domain concept -> give concept a small type.
6. **Repeated Switches** — same switch/if-cascade on same type recurs -> polymorphism or shared map.
7. **Shotgun Surgery** — one logical change forces scattered edits -> gather what changes together.
8. **Divergent Change** — one file/module edited for several unrelated reasons -> split by reason.
9. **Speculative Generality** — abstraction/params/hooks for spec'd-by-nobody needs -> delete/inline.
10. **Message Chains** — long `a.b().c().d()` navigation -> hide walk behind one method.
11. **Middle Man** — class/function mostly delegates onward -> cut it, call real target.
12. **Refused Bequest** — subclass/implementer ignores most inherited behavior -> prefer composition.

## 3. Dispatch Parallel Fresh-Context Reviewers

Dispatch both read-only reviewers in parallel, each with a **fresh context window**, then aggregate:

- **Standards reviewer**: give both diff commands, commit list, standards-source list and full smell baseline. Brief: per file/hunk report (a) violations of documented standards (cite file + rule), (b) baseline smells (name + quote hunk). Distinguish hard violations from judgement calls; repo standards override baseline; skip tooling-enforced items.
- **Spec reviewer**: give both diff commands, commit list, spec path/contents. Brief: report (a) spec requirements missing/partial, (b) unrequested scope creep, (c) requirements that look implemented but wrong; quote the spec line for each finding.

Specialist reviewers (security/performance/language/a11y) may run alongside when surfaces warrant; they must remain read-only.

## 4. Aggregate and Handle Feedback

Present `## Standards` and `## Spec` reports separately (verbatim or lightly cleaned). Do **not** merge or rerank across axes. End with one line: total findings per axis and the worst issue within each axis. Include severity, file:line, problem, impact, evidence and suggested fix.

- Fix **CRITICAL** immediately; fix **HIGH** before proceeding; fix or record follow-up with rationale for MEDIUM/LOW.
- Push back with technical reasoning if a finding is wrong; verify against code first (`receiving-code-review`).
- Rerun affected checks after fixes and confirm the reviewer's scenario is covered.

## Output Format

Two-axis report with per-axis counts/worst issue, findings list (severity/location/evidence/fix), verification evidence inspected and residual risks.
