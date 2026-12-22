---
name: security-release
tier: workflow
description: "Use as the default entry workflow for security review or release preparation, combining threat/secret checks, release preflight and fresh verification evidence. Loads specialist skills only as each phase starts."
requires: [security-hardening, verification-before-completion, shipping-and-launch]
---

# Security Release

Use this workflow entry for auth/input/network/filesystem/secret changes, a pre-release security check or a production launch/rollout.

## User-Visible Plan

Start with one short line naming this workflow and its phases. Name each specialist skill as its phase starts, keep skipped phases explicit with a reason, and let the user override the sequence.

## Phase Flow

1. **Security review** — load ``security-hardening`` when identify attack paths, secrets, access-control, injection and dependency/trust-boundary risks.
2. **Verify** — load ``verification-before-completion`` when after mitigations, rerun the relevant security and regression checks with fresh evidence.
3. **Release preflight** — load ``shipping-and-launch`` when environment variables, reproducible build, packed artifact smoke, migrations, staged rollout and rollback are in scope.

## Loading Contract

- This is a thin orchestration entry: load each required specialist skill's `SKILL.md` when its phase starts and follow that skill in full.
- Do not duplicate specialist instructions here; skip a phase only when it does not apply and say why.
- Keep the two-layer model: entry workflow first, specialist skills on demand. Direct specialist calls remain valid for expert users.
- If the request does not fit this workflow, fall back to `skill-router`/`using-skills` and recommend the closest entry workflow.

## Stop / Escalate

- Stop on plausible unmitigated attack paths, missing rollback/approval or unreproducible release evidence; never deploy or push without explicit authorization.
- Escalate to `doubt-driven-development` or `think-before-act` for high-stakes/irreversible choices.
