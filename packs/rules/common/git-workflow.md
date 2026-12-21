# Git Workflow

## Commits

- One logical change per commit; do not mix unrelated refactors or generated artifacts.
- Follow the repository's commit conventions; if none are specified, use Conventional Commits: `<type>(<scope>): <subject>` (English lowercase imperative, no trailing period, subject <=72 chars) with a body explaining what/why and validation.
- Stage only intended files; never commit secrets, `.env`, local MCP overrides, build artifacts or caches.
- Never bypass hooks with `--no-verify`. If a hook fails, fix the cause.
- Do not amend/rewrite published history; rewriting unpublished commits is allowed only when preserving the intended tree.

## Branches and Worktrees

- Create a focused branch for non-trivial work; keep `main`/release branches clean.
- Use isolated git worktrees for long-running or parallel work when available; ensure the worktree directory is ignored before creating it.
- Before switching/cleaning, inspect `git status` and preserve user changes.

## Pull Requests

- Include summary, motivation, test plan with actual commands/results and known risks.
- Ensure CI/checks pass and branch is current before requesting review.
- Do not push, open PRs or publish releases without explicit authorization.
- Address review feedback with verified fixes; record disagreement with technical reasoning.

## Recovery

Prefer `git diff`/`git status` inspection over destructive resets. If a bulk restore leaves files missing, verify index vs worktree counts and use a precise checkout; never assume a partial restore succeeded.
