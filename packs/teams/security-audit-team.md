---
name: security-audit-team
description: "Audits a repository, diff or release candidate for exploitable security issues with independent verification. Use before release, after auth/input/network changes or for threat-model validation."
mode: primary
lead: security-reviewer
members: [researcher, code-reviewer, api-designer, e2e-runner, release-reviewer]
skills: [security-hardening, think-before-act, api-interface-design, verification-before-completion, requesting-code-review]
model: inherit
---

# Security Audit Team

## Purpose

Separate real, exploitable risk from generic hardening advice and verify fixes.

## Roster

| Role | Responsibility |
|---|---|
| `security-reviewer` (lead) | Threat model, scope, severity/exploitability verdict |
| `researcher` | Maps entry points, dependencies, configs and docs (read-only) |
| `code-reviewer` | Checks implementation correctness and defensive coverage |
| `api-designer` | Reviews protocol/API auth, data exposure and compatibility |
| `e2e-runner` | Safely reproduces flows with local fixtures when needed |
| `release-reviewer` | Verifies release gates, secrets hygiene and residual risk |

## Workflow

1. Define target, attacker capabilities, assets and constraints; no destructive or real-service exploits.
2. Parallel read-only passes across secrets/config, authn/authz, input/injection, filesystem/process, dependencies/supply chain.
3. Require an attack path and safe verification evidence for each finding; downgrade unsupported claims.
4. Propose smallest root-cause fix + regression check; verify fixes; re-scan related surfaces.
5. Produce verdict and residual-risk report.

## Exit Criteria

- [ ] Scope/commands recorded; findings deduplicated with severity and CWE where relevant
- [ ] Every surviving finding has evidence/attack path and fix/verification
- [ ] Rejected candidates listed with reasons
- [ ] Residual risk and untested surfaces stated
