# Canonical full-stack API contract

For new examples in this repository use a same-origin browser /api boundary with an explicit mapping to versioned backend routes (e.g. /api/v1). The reference uses direct same-origin FastAPI serving a small browser UI; a real Next.js BFF must explicitly allowlist routes, enforce CSRF for cookie writes and forward request-scoped credentials only to trusted upstreams.

Keep the existing backend envelope to avoid an unplanned breaking change:
```json
{"error":{"code":"validation_error","message":"Invalid name","field":"name"},"request_id":"opaque-correlation-id"}
```
HTTP status remains authoritative. field is a nullable string for the first validation error; a future multi-field representation needs a compatible extension or versioned migration. Client maps it to a field error array and uses generic messages for 5xx or malformed payloads. Preserve WWW-Authenticate, Retry-After and cancellation. No raw input, stack trace or secrets in responses. Existing RFC 9457 APIs can retain their contract; do not mix formats silently.

Backend owns the OpenAPI artifact; generate clients from pinned tooling, review breaking changes, and fail CI on drift. Document 401/403/404/409/422/429/5xx, empty 204, pagination ordering, nullable/optional fields, ISO timestamps, decimal precision, idempotency and auth. Test runtime responses against the contract and actual client parser. Never expose unapproved fields or trust IDs for authorization.

References: [OpenAPI](https://spec.openapis.org/oas/latest.html), [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).
