---
name: observability-and-instrumentation
description: "Use when adding or reviewing production behavior that needs logs, metrics, traces, dashboards or alerts, or when diagnosing poor visibility. Instruments as you build with structured logs, RED/USE metrics, tracing, correlation and symptom-based alerting without leaking secrets."
---

# Observability and Instrumentation

Instrument while building so failures are diagnosable without guessing.

## Design

1. **Define questions**: what operators need to know (is it up? slow? failing? who is affected?) and key user/request flows.
2. **Logs**: structured fields (timestamp, level, service/module, request/trace id, event, error code), no secrets/PII/high-cardinality blobs; stable messages; log at boundaries and failures with context.
3. **Metrics**: RED for services (Rate, Errors, Duration) and USE for resources (Utilization, Saturation, Errors); counters/histograms with sensible labels; avoid unbounded label cardinality.
4. **Tracing**: propagate context/correlation IDs across service/process boundaries; span key operations and external calls; record errors/status.
5. **Alerts**: alert on user-visible symptoms (error budget/SLO, saturation), not every log line; include owner, runbook link and threshold rationale; avoid noisy flapping.
6. **Health/readiness**: expose liveness/readiness and dependency status where the runtime expects it; never leak config/secrets.
7. **Verify**: trigger a controlled error/slow path or unit test instrumentation; confirm logs/metrics/traces appear and redact sensitive data. Update dashboards/runbooks/docs.

## Checklist

- [ ] Logs are structured, correlated and secret/PII-free
- [ ] Critical operations have latency/error metrics
- [ ] Cross-boundary calls have trace/correlation propagation
- [ ] Alerts are actionable and linked to runbooks
- [ ] Instrumentation tested in a real/local run
