# Observability (common)

If it runs in production, it must be diagnosable without guesswork.

## Signals

- **Logs**: structured (time, level, service/module, trace/request id, event, error code); include context for failures; never log secrets, tokens or unnecessary PII; avoid high-cardinality blobs.
- **Metrics**: RED for request-driven services (Rate, Errors, Duration) and USE for resources (Utilization, Saturation, Errors); use counters/histograms and bounded label sets.
- **Traces**: propagate correlation/trace context across service/process boundaries; record spans around I/O and important operations; mark errors/status.
- **Alerts**: alert on user-visible symptoms/SLO burn and saturation, not every warning; include owner, threshold rationale and runbook.

## Instrument as You Build

Add instrumentation with new endpoints, jobs, pipelines and background tasks. Verify with controlled local failures/slow paths and tests that redaction works. Document dashboards/runbooks and keep config environment-driven.

## Privacy and Safety

Do not put credentials, auth headers, raw request bodies or personal data in logs/traces/metrics. Use sampling/redaction and least-privilege access to observability backends.

## Checklist

- [ ] Failures and slow paths produce actionable correlated evidence
- [ ] Secret/PII redaction verified
- [ ] Dashboards/alert ownership and runbook links exist
- [ ] Instrumentation tested in a real/local run
