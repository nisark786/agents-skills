---
name: database-evolution
description: Plan safe schema evolution, migrations, backfills, concurrency and recovery.
---

# database-evolution

Inventory schema, volume, locks and dependencies. Use expand/contract: add compatible fields, deploy dual-compatible code, backfill in bounded resumable batches, validate constraints, switch reads/writes, remove old fields only after rollback window. Review generated SQL, lock/statement timeouts, indexes and transaction behavior (concurrent index creation may need nontransactional migration). Separate migration role and ensure one runner. Test fresh and representative upgrades, mixed versions, failure/resume, backups and restoration. Irreversible data changes require explicit approval and recovery plan.

Read [engineering governance](../../AGENTS.md).
