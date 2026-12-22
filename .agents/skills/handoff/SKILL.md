---
name: handoff
description: "Use when ending a session, switching agents, moving to another directory/harness or pausing long-running work and another person/agent must continue. Produces a compact dated handoff with state caveats, suggested skills, decisions, evidence, pointers and next steps."
---

# Handoff

Compact the current context into a portable document so another agent or human can continue without rediscovering everything.

## Where and When

- Default to the OS temp directory (`$TMPDIR`, else `/tmp`; `%TEMP%` on Windows) for an ephemeral handoff unless the project/owner asks for a durable path (for example `.agents/memorys/status.md`, `docs/handoff/...`). Mention the path in your final message.
- Handoff is for portability (new harness, new directory/repo, colleague, or forking a side task mid-phase). For same-session continuation, continue; if context is irrelevant, clear it; if relevant and same harness/directory, a compact summary in place may be cheaper (see `context-engineering` phase boundaries).
- Start with the **date/time** written and tell the next agent every claim was true then and may have moved on: check branches/PRs/issues/state before acting on it.

## Handoff Contents

1. **Goal and next-session focus** (tailor if caller passed a focus description): what we are trying to accomplish, acceptance criteria and non-goals.
2. **Current state**: done / in progress / not started; branch/worktree and uncommitted files; generated artifacts status; last verified commit.
3. **Decisions and constraints**: important choices, trade-offs, links to ADRs/memory, approval boundaries, domain vocabulary/glossary pointers.
4. **Verification evidence**: exact commands run and results; what failed or remains unverified.
5. **Open issues and risks**: blockers, hypotheses, next questions, known pitfalls.
6. **Next steps**: ordered, small, actionable tasks with file paths/commands.
7. **Suggested skills**: name which skills the next agent should call for the work ahead (for example `systematic-debugging`, `requesting-code-review`, `shipping-and-launch`).
8. **Environment**: dependencies/tool versions, how to run/test locally (no secrets or local tokens).

## Rules

- Keep it short (aim <=1 page); reference specs/plans/ADRs/issues/commits/diffs by path or URL instead of duplicating them.
- Redact secrets, credentials, private tokens, PII and local-only override values.
- Distinguish verified facts from assumptions; do not claim tests passed if they were not run.
