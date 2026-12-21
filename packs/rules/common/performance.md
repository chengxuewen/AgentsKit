# Performance and Context Management

## Measure First

Never optimize from intuition. Record a baseline, profile the hot path, change one variable at a time and re-measure against the baseline. Record decisions and rollback conditions in memory/docs.

- Use benchmarks (`cargo bench`, `pytest-benchmark`, `go test -bench`, `vitest bench`), profilers/flamegraphs and browser performance traces appropriate to the stack.
- Separate measurement from production configuration; include workload size, hardware/OS and variability.
- Watch latency percentiles, throughput, memory/allocations, error rate and resource saturation.

## Web and UI

- Track Core Web Vitals (LCP, INP, CLS) and long tasks; avoid unnecessary re-renders, layout thrash, oversized bundles and blocking assets.
- Optimize images/fonts, lazy-load below-the-fold content and verify with real browser traces.

## Regression Gates

- Add benchmark/regression jobs to CI when performance is a requirement; compare against a stored baseline with an explicit threshold.
- Requirement: every performance claim includes before/after numbers and the exact command used.

## Context and Model Budgets (for agents)

- Keep instructions/skills concise; prefer progressive disclosure (metadata -> SKILL.md -> references) over loading everything.
- Do not fill the last part of a context window with large refactors or multi-file debugging; summarize/checkpoint state in memory/plan files.
- Choose lightweight models/roles for routine checks and stronger reasoning for architecture, security and ambiguous debugging; keep changes small and verifiable.
