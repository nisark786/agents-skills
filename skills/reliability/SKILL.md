---
name: reliability
description: Design and review operational reliability, observability, distributed failure handling, migrations, recovery and capacity.
---

# reliability

Read [governance](../../AGENTS.md). Define service indicators, SLOs and error budgets from user journeys; measure p50/p95/p99, throughput, errors and saturation. Propagate bounded deadlines, cancellation and backpressure; retry only safe operations with jitter and budgets. Use durable outbox/inbox, idempotency and recoverable leases where effects cross boundaries. Never promise exactly-once external effects. Distinguish liveness, readiness and startup, drain gracefully and roll out progressively. Instrument with OpenTelemetry and privacy-aware logs/metrics/traces; control cardinality and sampling. Set capacity budgets for workers, pools, memory and storage. Use expand-contract migrations, tested backups/PITR, RPO/RTO, runbooks and incident exercises. Test dependency outage, failover, duplicate delivery, partial commit and recovery. References: [Google SRE](https://sre.google/books/), [OpenTelemetry](https://opentelemetry.io/docs/).
