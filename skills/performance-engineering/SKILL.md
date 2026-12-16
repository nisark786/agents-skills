---
name: performance-engineering
description: "Profile latency, throughput, rendering, memory or infrastructure cost against a workload. Don't use for speculative rewrites or functional debugging without a performance symptom."
---

# performance-engineering

## Activation
Profile latency, throughput, rendering, memory or infrastructure cost against a workload. Don't use for speculative rewrites or functional debugging without a performance symptom.

## Inspect first
Follow the [persistent rules](../../AGENTS.md). Collect the affected journey, dataset size, traffic shape, cold and warm behavior, target percentile and cost ceiling. Inspect available traces and measurement permissions.

## Decision tree
Slow UI → separate network, hydration, long tasks and layout. Slow API → trace queue, pool, query and upstream time. Expensive batch → measure throughput, memory and I/O per accepted row.

## Workflow
1. Define a repeatable baseline with error rate, concurrency, sample count and resource limits.
2. Find the dominant span. Inspect representative plans on disposable data or capture browser profiles. Change one cause at a time.
3. Repeat under identical load. Compare p50/p95/p99, errors, memory and cost per successful operation. Document trade-offs and rollback thresholds.

## Mandatory rules
Bound experiments, preserve authorization and check realistic tenant and data skew.

## Prohibited behaviors
Do not load-test production without authorization, run mutating EXPLAIN ANALYZE on live data, or claim speedups from a single run.

## Conditional references
- [UI budgets](../../frontend/performance-optimization.md) for rendering.
- [Database and API profiling](../../backend/performance.md) for server work.

## Verification gates
Check the target journey plus adjacent paths for regressions, including cold cache and saturation. Report unmeasured outcomes explicitly.

## Completion criteria
Give the decision, affected paths, observed evidence, unexecuted checks and residual risk. Respect read-only scope.
