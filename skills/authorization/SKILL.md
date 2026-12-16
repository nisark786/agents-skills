---
name: authorization
description: "Implement or review permissions, RBAC/ABAC, tenant isolation, object/field access and privilege changes. Don't use for login UI alone (frontend) or cryptographic identity protocol design alone (security)."
---

# authorization

## Activation
Implement or review permissions, RBAC/ABAC, tenant isolation, object/field access and privilege changes. Don't use for login UI alone (frontend) or cryptographic identity protocol design alone (security). If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read identity authority, membership schema, permission matrix, protected resources and all access paths. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Simple roles plus resource ownership first; ABAC/relationship policies when required; RLS optional defense in depth, not a substitute.

## Workflow
1. Define subject/action/resource/tenant/context and default-deny policy.
2. Enforce current permissions and field allowlists at server boundaries and scope all queries, exports, jobs, caches and subscriptions.
3. Protect sensitive writes against concurrent revocation where needed; audit privileged operations.

## Application check
Trace each grant to the actual predicate on reads, counts, suggestions, bulk writes, exports, files, cache hits and jobs. Test two principals within a tenant and a foreign tenant. Verify stale sessions cannot retain access after revocation.

## Mandatory rules
Treat caller IDs and tenant headers as untrusted selection hints; verify membership.

## Prohibited behaviors
Do not rely on hidden buttons, guessed IDs, unchecked claims or global administrator shortcuts.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [dependency-injection.md](../../backend/dependency-injection.md) — authoritative principal and tenant resolution.
- [authentication.md](../../backend/authentication.md) — session revocation.
- [crud-patterns.md](../../backend/crud-patterns.md) — scoped queries.
- [authentication-patterns.md](../../frontend/authentication-patterns.md) — UI permission hints.

## Verification gates
Test anonymous, wrong role, cross-tenant, mass assignment, revoked membership and store outage.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
