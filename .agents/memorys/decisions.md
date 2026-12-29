# Decisions

- Authoritative decision record: [docs/adr/README.md](../../docs/adr/README.md) (English) and [docs/zh-CN/adr/README.md](../../docs/zh-CN/adr/README.md) (简体中文). Full ADR text, statuses and amendments live under `docs/adr/` with mirrors under `docs/zh-CN/adr/`; historical implementation batches and rationale live in the ADRs and `CHANGELOG.md`.
- Local conventions:
  - Record new or amended architectural decisions as ADRs, update both ADR indexes, and keep `PROTOCOL.md`/docs mirrors aligned before contract-affecting implementation.
  - ADR-0006 commit conventions apply to humans and agents: English imperative conventional header, body explaining what/why, truthful validation commands/results, no hook bypass, and no AI/tool attribution trailers unless the owner requests them.
  - Current runtime/feature status and deferred scope are tracked in [status.md](status.md), [backlog.md](backlog.md) and the active remediation/long-range plans; do not duplicate per-batch summaries here.
  - Historical ADR/CHANGELOG entries keep provenance notes; active docs must not repeat obsolete claims such as reserved/unimplemented flags or read-only `init`/`sync` behavior (ADR-0013, ADR-0031).
