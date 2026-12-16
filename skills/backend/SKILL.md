---
name: backend
description: "Implement, review or debug Python FastAPI APIs, SQLAlchemy, database access, workers and caching. Don't use for UI-only work (frontend), schema migration planning alone (database-evolution), or pipeline design alone (data-engineering)."
---

# backend

## Activation
Implement, review or debug Python FastAPI APIs, SQLAlchemy, database access, workers and caching. Don't use for UI-only work (frontend), schema migration planning alone (database-evolution), or pipeline design alone (data-engineering). If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Inspect Python/runtime locks, endpoint contracts, domain boundaries, transaction scope, identity model, database and deployment topology. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Synchronous request for bounded work; durable worker for recoverable long work. Use primary reads for invariants; replicas only for lag-tolerant reads. Prefer existing architecture.

## Workflow
1. Define domain invariants, DTOs, authorization and transaction ownership.
2. Implement scoped queries and bounded I/O; commit before returning success.
3. Test negative paths, rollback, concurrency and compatibility in affected boundaries.

## Application check
Use scoped projections for reads, totals and writes. Give either the service or dependency sole commit ownership. A flush is insufficient for publishing effects. Confirm failed commits produce neither success nor cache invalidation.

## Mandatory rules
Authorize server-side, validate inputs, isolate tenants, use one session per concurrent task and preserve cancellation.

## Prohibited behaviors
Do not share sessions, commit after success, trust tenant headers or introduce unbounded retries.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [setup.md](../../backend/setup.md) — new scaffold.
- [models-schemas.md](../../backend/models-schemas.md) — persistence and DTOs.
- [database.md](../../backend/database.md) — transactions and pools.
- [dependency-injection.md](../../backend/dependency-injection.md) — request and auth boundaries.
- [routers-endpoints.md](../../backend/routers-endpoints.md) — API endpoints.
- [authentication.md](../../backend/authentication.md) — identity/session lifecycle.
- [crud-patterns.md](../../backend/crud-patterns.md) — CRUD queries.
- [file-uploads.md](../../backend/file-uploads.md) — storage.
- [websockets.md](../../backend/websockets.md) — live transport.
- [error-handling.md](../../backend/error-handling.md) — error contract.
- [validation-middleware.md](../../backend/validation-middleware.md) — middleware.
- [caching.md](../../backend/caching.md) — cache consistency.
- [background-tasks.md](../../backend/background-tasks.md) — durable work.
- [testing-patterns.md](../../backend/testing-patterns.md) — backend tests.
- [performance.md](../../backend/performance.md) — measured bottlenecks.
- [deployment.md](../../backend/deployment.md) — deployment.

## Verification gates
Run relevant lint, types, API and real dependency tests; verify migrations and failure paths when changed.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
