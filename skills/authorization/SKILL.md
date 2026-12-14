---
name: authorization
description: Implement and review server-side function, object, field and tenant authorization.
---

# authorization

Default deny. Define subject, action, resource, tenant and context; validate session and current permissions at each trust boundary. Never trust caller-supplied tenant/role or client UI guards. Scope all queries, counts, exports, search, jobs, storage, cache and subscriptions. Enforce writable and readable field allowlists. Use database constraints and optional RLS as defense in depth; test connection-pool context reset and privileged bypass. For privileged mutations protect against concurrent role/revocation changes, require appropriate reauthentication and audit. Test anonymous, wrong role, wrong tenant, guessed ID, mass assignment, privilege escalation and revocation. Use external policy engines only when complexity warrants.

Read [engineering governance](../../AGENTS.md).
