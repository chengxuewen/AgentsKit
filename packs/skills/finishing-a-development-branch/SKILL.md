---
name: finishing-a-development-branch
description: "Use when implementation is complete and tests pass, before deciding how to integrate the work. Verifies tests, identifies the base branch and presents structured options to merge, open a pull request, keep the branch or discard it."
---

# Finishing a Development Branch

**Principle:** verify tests -> present options -> execute the chosen option -> clean up.

## Steps

1. **Verify tests/checks** in the current worktree. If anything fails, stop and show the failing output; do not offer merge/PR until green.
2. **Identify the base branch** (`git merge-base HEAD main` or repository default; ask if ambiguous).
3. **Summarize the change** with commit list, files changed, test commands/results and known residual risks.
4. **Present exactly these choices** (plus any project-specific rule):
   - Merge back to `<base-branch>` locally
   - Push and create a pull request (only if authorized)
   - Keep the branch/worktree as-is for later
   - Discard this work
5. **Execute only the chosen option.** Never push or delete work without explicit approval. For discard, confirm and use safe git commands.
6. **Clean up** merged worktrees/branches only when requested or per approved workflow; verify final `git status`.
