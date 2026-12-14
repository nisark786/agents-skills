---
name: architecture
description: Select or review architecture, system boundaries, scalability, data ownership, integration contracts and cost tradeoffs.
---

# architecture

Read [governance](../../AGENTS.md). Determine business invariants, workloads, data classification, latency and availability targets, RPO/RTO, cost and team constraints. Record an ADR: problem, alternatives (including no change), chosen design, tradeoffs, assumptions, validation, migration and reversal. Default to clear domain boundaries in a modular monolith; extract a service only when independent scaling, ownership, deployment or isolation outweighs distributed complexity. Select synchronous calls vs asynchronous messaging based on consistency and recovery. Define contracts, ownership, versioning, retry semantics, tenancy and capacity. Model load and failure before selecting infrastructure. Review simplicity, security, maintainability and total cost. Revisit when measured assumptions change.
