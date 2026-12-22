---
name: shipping-and-launch
description: "Use before deploying a release or enabling a user-facing feature in production. Runs a release preflight checklist for environment variables, reproducible build, tests, feature flags, migrations, observability, staged rollout, rollback plan and post-launch verification with evidence."
---

# Shipping and Launch

Faster is safer when every launch is reversible and observable. Ship only when every checklist item has recorded evidence.

## Pre-Launch Checklist

- [ ] **Environment/config**: required environment variables and defaults compared with `.env.example`/deployment config; secrets present in the target environment but never committed; feature flags/permissions/network/DNS/TLS/quota checked.
- [ ] **Build/artifacts**: CI checks green (tests, lint/typecheck, security scan, build, artifact smoke test); test the **packed/released artifact** (not source or `@latest`) in an isolated throwaway environment (`env -i`, clean HOME/XDG/temp dirs) where practical; record exact artifact/version/model/runtime/command/result and limitations; reproducible build/artifact checksum recorded; version/changelog/docs/migration notes updated; generated artifacts come from source.
- [ ] **Data/migrations**: database/schema migrations compatible or rollback-ready; backups considered for destructive changes.
- [ ] **Observability**: logs/metrics/traces/alerts cover new paths; dashboards/health checks ready.
- [ ] **Rollback/disable**: rollback or feature-disable procedure documented with command/steps, owner, trigger conditions/thresholds and previous artifact/flag availability; kill switch works independently of deployment.
- [ ] **Quality evidence**: accessibility/performance/security checks and browser/DevTools journeys recorded where relevant.
- [ ] **Authorization**: explicit owner approval to deploy/publish; do not push/publish/deploy without it.

## Rollout

1. Start with a canary/small percentage or internal environment if possible.
2. Monitor error rate, latency, saturation and user-facing symptoms for an agreed window.
3. Progress in stages; pause/rollback on thresholds. Keep flag kill-switch working independently of deployment.
4. Communicate status/known issues/rollback decision to stakeholders.

## Post-Launch

Verify critical user journeys with fresh evidence, confirm dashboards/alerts, watch support/error reports, and remove temporary flags/dead code after rollout. Record incidents/lessons in memory and update docs.

## Release Record

List each checklist item with its evidence (command, result, link/screenshot/checksum), the owner/approver, rollout stages and rollback decision point. Never claim "shipped" without deployment/verification evidence; avoid big-bang changes when a reversible staged path exists.
