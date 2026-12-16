---
name: reliability
description: "Design or diagnose service reliability, asynchronous recovery, observability, capacity and dependency failure handling. Don't use for isolated styling or ordinary CRUD without operational risk; use debugging for a narrow bug."
---

# reliability

## Activation
Design or diagnose service reliability, asynchronous recovery, observability, capacity and dependency failure handling. Don't use for isolated styling or ordinary CRUD without operational risk; use debugging for a narrow bug. If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Identify user journeys, SLOs, error budgets, failure dependencies, queues, resources and recovery targets. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Bounded synchronous work first; durable asynchronous processing for recoverable effects; retries only for safe/idempotent operations.

## Workflow
1. Define failure modes, deadlines, cancellation, backpressure and retry budgets.
2. Instrument relevant metrics/logs/traces with bounded cardinality and redaction.
3. Set recovery/runbook, health checks and capacity budgets proportional to risk.

## Application check
For durable effects pair a transactional outbox with consumer deduplication in the same transaction as the local effect. Bound leases, retries and dead-letter recovery. For external calls use provider idempotency or reconciliation. Test crashes on both sides of acknowledgement and out-of-order events.

## Mandatory rules
Protect durable effects against replay and partial failure; verify recovery rather than promise exactly once.

## Prohibited behaviors
Do not retry unboundedly, hide errors or use availability claims without evidence.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [background-tasks.md](../../backend/background-tasks.md) — outbox and retry.
- [caching.md](../../backend/caching.md) — cache outage.
- [performance.md](../../backend/performance.md) — capacity.
- [deployment.md](../../backend/deployment.md) — operational readiness.
- [analytics-monitoring.md](../../frontend/analytics-monitoring.md) — privacy-aware telemetry.

## Verification gates
Test applicable dependency outage, duplicate delivery, partial commit and recovery; measure relevant SLO indicators.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
