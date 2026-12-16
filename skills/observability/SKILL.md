---
name: observability
description: "Design or repair logs, metrics, traces, service objectives and actionable alerts. Don't use for ordinary feature edits without telemetry impact or incident diagnosis alone."
---

# observability

## Activation
Design or repair logs, metrics, traces, service objectives and actionable alerts. Don't use for ordinary feature edits without telemetry impact or incident diagnosis alone.

## Inspect first
Follow the [persistent rules](../../AGENTS.md). Identify service owners, trust boundaries, privacy classes, existing SDKs, retention and the failure the operator must detect.

## Decision tree
User-visible availability → success ratio. Tail delay → histogram. Cross-service diagnosis → trace context. Privileged change → separate durable audit event.

## Workflow
1. Define numerator, denominator, time window, exclusions, alert owner and response action.
2. Propagate validated trace context through Next.js, FastAPI and jobs. Generate independent request IDs. Use route templates, status classes and bounded error codes.
3. Simulate one success, timeout and failed export in a fixture. Check sampling, redaction and alert recovery with the on-call runbook.

## Mandatory rules
Allowlist fields at collection and export. Bound buffers, sampling and cardinality. Check failure isolation and retention.

## Prohibited behaviors
Never log credentials, student data, raw request bodies or sensitive query strings. Never use individual IDs as metric labels or sampled traces as an audit ledger.

## Conditional references
- [Client telemetry](../../frontend/analytics-monitoring.md) for browser events.
- [Request errors](../../backend/error-handling.md) for correlation.

## Verification gates
Trace one request across boundaries. Inspect exported fields, dropped samples, synthetic alert and recovery. Report visibility gaps.

## Completion criteria
Give the decision, affected paths, observed evidence, unexecuted checks and residual risk. Respect read-only scope.
