---
name: shipping-and-launch
description: "Use before deploying a release or enabling a user-facing feature in production. Verifies pre-launch checks, feature flag lifecycle, staged rollout, monitoring, rollback and post-launch validation with evidence."
---

# Shipping and Launch

Faster is safer when every launch is reversible and observable.

## Pre-Launch Checklist

- [ ] CI/checks green: tests, lint/typecheck, security scan, build, artifact smoke test
- [ ] Version/changelog/docs/migration notes updated; generated artifacts from source
- [ ] Feature flags/config defaults reviewed; secrets not committed; environment readiness verified
- [ ] Database migrations compatible/rollback-ready; backups considered for destructive changes
- [ ] Observability in place: logs/metrics/traces/alerts for new paths
- [ ] Rollback/disable plan documented with owner and trigger conditions
- [ ] Accessibility/performance/security checks recorded where relevant
- [ ] Explicit owner authorization to deploy/publish

## Rollout

1. Start with a canary/small percentage or internal environment if possible.
2. Monitor error rate, latency, saturation and user-facing symptoms for an agreed window.
3. Progress in stages; pause/rollback on thresholds. Keep flag kill-switch working independently of deployment.
4. Communicate status/known issues/rollback decision to stakeholders.

## Post-Launch

Verify critical user journeys with fresh evidence, confirm dashboards/alerts, watch support/error reports, and remove temporary flags/dead code after rollout. Record incidents/lessons in memory and update docs.

## Guardrails

Never claim "shipped" without deployment/verification evidence; do not push/publish/deploy without authorization; avoid big-bang changes when a reversible staged path exists.
