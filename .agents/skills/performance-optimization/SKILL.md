---
name: performance-optimization
description: "Use when latency, throughput, memory, rendering or bundle size regresses or is a stated requirement. Measures a baseline, profiles bottlenecks, changes one variable at a time and verifies gains with reproducible evidence."
---

# Performance Optimization

Measure -> profile -> optimize one variable -> verify -> record.

## Triggers

Stated latency/throughput/memory budgets, regressions after pipeline changes, slow UI/render, release readiness or explicit performance requests.

## Method

1. **Define metric and baseline**: workload, environment, hardware/OS, percentile (p50/p95/p99), command used. Save baseline before changes.
2. **Profile**: flamegraphs/perf/cachegrind/allocator/DevTools trace/benchmark harness; locate the dominant cost instead of guessing.
3. **Trace pipelines**: time each hop across entry -> processing -> serialization -> transport -> consumption -> render; distinguish app time from network/environment.
4. **Optimize one thing** at the hot path (remove allocation/copy, batch I/O, add index/cache, reduce re-renders, lazy-load assets). Keep correctness tests green.
5. **Re-measure** against baseline; check for regressions in other dimensions. Record before/after numbers and trade-offs in decisions memory.
6. **Guard** important metrics with benchmark CI thresholds where feasible.

## Discipline

- No optimization without measured evidence; no micro-optimizing cold paths.
- For UI: optimize Core Web Vitals/long tasks, images/fonts, code-splitting and list virtualization; verify with real browser traces.
- Document workload assumptions and uncertainty; do not compare numbers from different environments.
