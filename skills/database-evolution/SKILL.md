---
name: database-evolution
description: "Plan or implement schema migrations, indexes, backfills and database compatibility changes. Don't use for read-only query tuning (backend/debugging) or ordinary data import (data-engineering)."
---

# database-evolution

## Activation
Plan or implement schema migrations, indexes, backfills and database compatibility changes. Don't use for read-only query tuning (backend/debugging) or ordinary data import (data-engineering). If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Read current schema/migrations, volume, locks, consumers, deployment overlap and backup policy. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Additive compatible migration first; expand-contract for breaking changes; destructive removal only after rollback window and approval.

## Workflow
1. Review SQL and lock duration; select bounded resumable backfill and validation strategy.
2. Plan mixed-version deployment, one migration runner and least-privilege role.
3. Test fresh and representative upgrades, failure/resume and restoration.

## Application check
Capture baseline row counts and lock budget. Expand additively, deploy compatible readers, resume backfill by stable key and compare old and new values. Contract only after old writers drain. Stop on lock or lag threshold. Rehearse forward repair or restore on a disposable copy.

## Mandatory rules
Protect data integrity and use explicit approval for irreversible changes.

## Prohibited behaviors
Do not auto-drop columns, run destructive production migrations or assume downgrade restores data.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [database.md](../../backend/database.md) — transaction and migration patterns.
- [models-schemas.md](../../backend/models-schemas.md) — model/schema boundaries.
- [deployment.md](../../backend/deployment.md) — migration rollout.
- [testing-patterns.md](../../backend/testing-patterns.md) — upgrade tests.

## Verification gates
Record migration commands, upgrade evidence, rollback/recovery and remaining risks.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
