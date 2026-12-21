# Development Workflow

## 1. Research and Reuse

Before implementing, inspect existing project code, `.agents/memorys/` decisions/pitfalls, local conventions and official upstream documentation. Prefer proven libraries and existing internal utilities over net-new code. Check package registries and license/security implications before adding dependencies.

## 2. Plan First

For non-trivial work, produce a short plan: goal, scope/non-goals, files to touch, verification commands, risks and rollback. Use the `writing-plans` skill for multi-step work and `think-before-act` for uncertain/risky decisions.

## 3. Confirmation Gate

Get explicit user confirmation before executing multi-step plans, changing architecture/contracts/directory structure/dependencies/build config, or performing destructive/external actions. Silence, timeouts and "continue" discussion are not approval. Trivial reversible local fixes may proceed with a concise explanation.

## 4. Implement Incrementally

Use thin vertical slices: implement -> verify -> test -> commit. Keep the workspace compiling/tests green between slices. Use `incremental-implementation` for multi-layer changes and `test-driven-development` for new behavior.

## 5. Test and Verify

Run focused tests after each change and the broader relevant suite before review. Verify with fresh command output; do not claim success from stale runs.

## 6. Review

Run the checks in `common/code-review.md` and use specialist roles for security, performance, language and documentation review. Fix CRITICAL/HIGH findings before continuing.

## 7. Commit and Integrate

Follow the project's commit policy (`git-workflow.md` or repository-specific rules), stage only intended files, run hooks, and do not push/open a PR without authorization. Update `.agents/memorys/` and docs when decisions, conventions or pitfalls change.

## 8. Learn

After failures or long debugging sessions, capture root cause and prevention rules with the `lesson-review` skill or the project's memory workflow.
