---
name: data-engineering
description: Design reliable ingestion, mapping, transformation, validation, lineage, reconciliation and recoverable data processing.
---

# data-engineering

Separate immutable raw evidence, normalized staging, validated canonical data and publication. Capture source URI, fetch time, source version/hash, schema and transformation version, provenance and validation outcomes. Use deterministic keys, unique constraints, idempotent ingestion, explicit null/unknown semantics, quarantine invalid records and preserve history. Reconcile counts, duplicates, mappings and referential integrity; never silently overwrite uncertain values. Publish atomically after approval/quality gates, support replay, backfill and rollback. Bound crawls, honor source policies and protect sensitive data. Benchmark Polars/DuckDB/Arrow only when workload justifies them. Test malformed input, schema drift, duplicate events, partial batches and conflicting sources.

Read [engineering governance](../../AGENTS.md).
