---
name: data-engineering
description: "Design or implement ingestion, mapping, validation, provenance, normalization, reconciliation and publication pipelines. Don't use for ordinary CRUD (backend) or schema-only migration (database-evolution)."
---

# data-engineering

## Activation
Design or implement ingestion, mapping, validation, provenance, normalization, reconciliation and publication pipelines. Don't use for ordinary CRUD (backend) or schema-only migration (database-evolution). If explicitly requested, honor the task scope; combine skills only when the changed boundary requires them.

## Inspect first
Identify source contracts, quality rules, canonical identifiers, lineage, privacy, volume and publishing requirements. Follow the [persistent engineering rules](../../AGENTS.md); do not replace existing project conventions without justification.

## Decision tree
Small data → simple SQL/Python; measured analytical workloads → evaluate columnar tools; recoverable batches for partial failures.

## Workflow
1. Separate raw evidence, staging, validated canonical data and publication; capture source version/hash and transformation lineage.
2. Use deterministic keys, explicit unknown semantics, quarantine, deduplication and idempotent processing.
3. Reconcile counts, relationships and conflicts; publish atomically after quality gates and support replay/backfill.

## Application check
Record source, capture time, license, schema version, content hash and transformation version. Stage before publication. Quarantine malformed or ambiguous identities. Reconcile accepted, rejected, duplicate and deleted counts with the source. Advance the watermark only after durable writes. Test late arrivals, replay, schema drift and index rebuild with a reversible alias switch. Test search facets, relevance and visibility against labeled cases.

## Mandatory rules
Preserve evidence and history consistent with retention/privacy rules; never overwrite uncertain values silently.

## Prohibited behaviors
Do not treat missing data as zero, assume source authority or publish partial invalid batches.

## Conditional references
Open only the matching reference(s); do not read the whole library by default. If a reference conflicts with an invariant or installed-version evidence, resolve the conflict before copying its example.
- [background-tasks.md](../../backend/background-tasks.md) — recoverable ingestion.
- [database.md](../../backend/database.md) — transaction and storage choices.
- [file-uploads.md](../../backend/file-uploads.md) — untrusted source files.
- [technology-radar.md](../../docs/technology-radar.md) — analytical tool evaluation.

## Verification gates
Test malformed input, schema drift, duplicates, conflicting sources, partial failures and replay.

## Completion criteria
Report changed files or review findings, relevant decisions, actual verification results and unresolved risks. Do not claim completion of unexecuted checks. For read-only tasks do not modify project files.
