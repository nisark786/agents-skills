---
name: api-contracts
description: "Design or change API schemas, error envelopes, pagination, generated clients and compatibility. Don't use for visual UI changes without API impact (frontend) or database-only migration (database-evolution)."
---

# api-contracts

## Activation
Design or change API schemas, error envelopes, pagination, generated clients and compatibility. Don't use for visual UI changes without API impact (frontend) or database-only migration (database-evolution). If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read authoritative OpenAPI/schema, consumers, generated artifacts and compatibility policy. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Preserve existing wire format; use additive compatible changes when possible; version breaking changes with migration.

## Workflow
1. Specify status, payload, nullability, pagination, time/decimal, authentication and idempotency.
2. Generate clients with compatible pinned tools; validate runtime input and responses where necessary.
3. Review schema diff and real client/server requests.

## Application check
Diff normalized OpenAPI and generated client types in CI. Exercise an old client against the new server. Treat newly required inputs, removed fields and new closed-enum cases as compatibility decisions. Document deprecation windows and consumer migration evidence.

## Mandatory rules
One authoritative contract; preserve relevant headers and cancellation; avoid leaking internal fields.

## Prohibited behaviors
Do not silently change error formats or handwrite competing types when generation is available.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [api-contract.md](../../docs/api-contract.md) — canonical example contract.
- [api-integration.md](../../frontend/api-integration.md) — client error parsing.
- [routers-endpoints.md](../../backend/routers-endpoints.md) — endpoint schemas.
- [error-handling.md](../../backend/error-handling.md) — server errors.

## Verification gates
Run contract tests and regeneration/drift checks where configured; report absent baseline.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
