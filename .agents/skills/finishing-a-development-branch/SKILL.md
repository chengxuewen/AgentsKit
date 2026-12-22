---
name: finishing-a-development-branch
description: "Use when implementation is complete and tests pass, before deciding how to integrate the work. Verifies tests, identifies the base branch, presents structured integration options and shapes PR bodies with visual summary, before/after evidence and merge-danger assessment."
---

# Finishing a Development Branch

**Principle:** verify tests -> present options -> execute chosen option -> clean up.

## Steps

1. **Verify tests/checks** in the current worktree. If anything fails, stop and show failing output; do not offer merge/PR until green.
2. **Identify the base branch** (`git merge-base HEAD main` or repository default; ask if ambiguous).
3. **Summarize the change** with commit list, files changed, test commands/results and known residual risks; use project domain vocabulary.
4. **Present exactly these choices** (plus any project-specific rule):
   - Merge back to `<base-branch>` locally
   - Push and create a pull request (only if authorized)
   - Keep the branch/worktree as-is for later
   - Discard this work
5. **Execute only the chosen option.** Never push or delete work without explicit approval. For discard, confirm and use safe git commands.
6. **Clean up** merged worktrees/branches only when requested or per approved workflow; verify final `git status`.

## PR Body Shape

When creating a PR body (skip preambles, keep prose brief, use project domain language):

```markdown
## Summary

<smallest visual that makes the change clear>

## Evidence

- **Before:** <screenshot/output/failing test run>
  **After:** <screenshot/output/passing test run>

## Merge Danger

**Door:** <one-way or two-way>

**Blast Radius:** <one-word description>
```

- **Summary visual**: pick the smallest view answering what changed — pseudocode for logic/algorithm, call tree for control flow, component tree for UI structure, shallow file tree for responsibility/refactor, Mermaid for interactions/data flow, or a focused diff when surrounding shape exists. One or several as useful; don't overwhelm.
- **Evidence**: concrete evidence the change works; before/after screenshots when visual (S-tier), execution-based test/console outputs (A-tier); show exact failing-then-passing test where relevant.
- **Merge Danger**: classify one-way (hard/impossible to reverse) vs two-way (cheap rollback) door, and one-word **blast radius** plus optional ramifications (layout shift, consumer breakage, mobile readiness, data/API effects).
- Never claim evidence you did not gather; link CI/logs/screenshots rather than inventing.
