# One feature across Next.js and FastAPI

Choose the established owner per resource. For a new FastAPI-owned domain the default path is browser → Next.js presentation → request-scoped typed adapter → FastAPI → transaction → PostgreSQL. Server Components can call FastAPI directly. Introduce a BFF only for a concrete browser, credential or composition need. Next-only domains may have their own persistence. Never write the same aggregate through two authorities.

## Select the work

| Change | Load when needed | Evidence |
|---|---|---|
| Unclear actors or transitions | requirements-engineering | Accepted and rejected transitions, actor, invariant |
| Cross-layer wire shape | api-contracts | Old and new consumer compatibility, regenerated types |
| Tenant or resource access | authorization | Denied foreign IDs, changed role, counts and exports |
| Schema evolution | database-evolution | Mixed-version tests and recovery point |
| API or UI detail | backend or frontend | Only affected reference and boundary tests |
| Job, cache or retry | reliability | Replay, lag, failure and recovery |
| Release | production-readiness | Canary owner, rollback threshold and recovery evidence |

If a specialist is absent, use the explicit checks here and report missing coverage. Do not automatically read all specialists.

## Example acceptance path

A school editor changes a grade's capacity for a given academic year. Define whether capacity means a published estimate or a reservable quantity. Derive editor and tenant from verified membership. Validate grade/year ownership and capacity constraints. Require expected version on change. Allow only documented fields. A stale editor gets the documented conflict and fresh state. A foreign editor cannot infer the count.

1. Define the response DTO and error schema before changing consumers. Plan expand → migrate → contract. Keep old clients working during rollout.
2. In one transaction check permission and expected state, perform a conditional write, store the audit event and any outbox record. Never report success on rollback. Idempotency keys bind principal, operation and payload digest.
3. FastAPI owns authoritative validation. Next validates presentation inputs, handles field errors, pending and conflict states, and restores focus. Never accept a browser-supplied role or trust a hidden field. Preserve cancellation, timeouts and safe correlation.
4. After commit return authoritative state. Invalidate affected client and server caches according to freshness needs. A failed refresh must not cause an automatic duplicate write.
5. Test two simultaneous editors, two schools, revoked access, malformed payload, commit failure and a fresh browser read. Link outcomes to acceptance criteria. For migrations rehearse retry and rollback on disposable data.

Keep data collection minimal. Record retention, access, deletion and redaction for personal information. Search results, suggestions, count facets and index updates inherit the same visibility rules.
