---
name: using-git-worktrees
description: "Use when starting feature work that needs isolation from the current workspace or before executing an implementation plan. Creates a safe git worktree on a new branch after verifying directory ignore rules and a clean test baseline."
---

# Using Git Worktrees

Isolate long-running or parallel work without switching the main checkout.

## Directory Selection

1. Use an existing `.worktrees/` or `worktrees/` directory if the project already has one (`.worktrees` preferred).
2. Check project instructions for a configured worktree location.
3. Otherwise ask the owner where to create worktrees (project-local hidden directory vs a global location).

## Safety Verification

Before creating a project-local worktree directory:
- Confirm it is git-ignored (`git check-ignore -q .worktrees`); if not, add it to `.gitignore` and commit/ask as appropriate.
- Ensure `git status` is understood; do not overwrite uncommitted user work.

## Workflow

1. Choose branch name from the task/plan; verify the branch/worktree does not already exist.
2. Create worktree from the agreed base branch: `git worktree add <dir> -b <branch> <base>`.
3. Run the project's setup and baseline tests in the worktree; stop if the baseline is already red and report it before making changes.
4. Report the worktree path, branch and baseline result, then continue implementation there.
5. When done, use `finishing-a-development-branch`; remove the worktree only after merge/cleanup approval.

## Guardrails

- Do not create nested worktrees inside untracked directories or inside `.agents/`.
- Never run destructive git cleanup on the main worktree without explicit approval.
