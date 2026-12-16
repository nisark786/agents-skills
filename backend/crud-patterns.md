# Scoped data access with FastAPI and SQLAlchemy

Inspect the schema, identity authority, deletion rules and existing transaction owner. Prefer feature queries or an existing repository. Introduce a shared base only for genuinely identical invariants.

## Choose scope before constructing a query

- Tenant data requires a verified, operation-specific grant. Use [principal resolution](dependency-injection.md) in the same transaction. A request field can select a tenant but cannot confer access. Lock membership for sensitive writes or check its current version atomically.
- Add owner, team or visibility predicates whenever membership alone is insufficient. Deny missing scope. Use a separate audited operation for global administration.
- Global resources need an explicit policy too. Never interpret a missing tenant as global access.
- Enforce composite foreign keys and unique constraints including tenant where appropriate. Whitelist output DTO fields. Never bind arbitrary body keys with setattr.

## Tenant-wide editor example

SQLAlchemy 2.x fragments for a tenant-wide read or edit grant. The service supplies the corresponding grant for each operation. The session belongs to the caller. Item has UUID id, tenant_id, name, version and nullable deleted_at. Return projected DTOs. Map an absent row to the agreed non-disclosing response. Keep read and mutation permissions separate.

```python
from sqlalchemy import func, select, update

def visible(grant):
    return (Item.tenant_id == grant.tenant_id, Item.deleted_at.is_(None))

async def page(db, grant, limit, after=None):
    if not 1 <= limit <= 100:
        raise ValueError("limit out of range")
    scope = visible(grant)
    total = await db.scalar(select(func.count()).select_from(Item).where(*scope))
    query = select(Item.id, Item.name, Item.version).where(*scope)
    if after is not None:
        query = query.where(Item.id > after)
    rows = await db.execute(query.order_by(Item.id).limit(limit))
    return total, rows.mappings().all()

async def create(db, grant, dto):
    row = Item(tenant_id=grant.tenant_id, name=dto.name, version=1)
    db.add(row)
    await db.flush()
    return row.id

async def rename(db, grant, item_id, expected, dto):
    stmt = (update(Item)
            .where(*visible(grant), Item.id == item_id, Item.version == expected)
            .values(name=dto.name, version=Item.version + 1)
            .returning(Item.id, Item.version))
    return (await db.execute(stmt)).one_or_none()

async def archive(db, grant, item_id, expected):
    stmt = (update(Item)
            .where(*visible(grant), Item.id == item_id, Item.version == expected)
            .values(deleted_at=func.now(), version=Item.version + 1)
            .returning(Item.id))
    return await db.scalar(stmt)
```

For a single read add `Item.id == item_id` to `where(*visible(grant))`. Apply the same scope to exists, relation loaders, exports and aggregates. Use an authorized re-read before distinguishing a version conflict from a missing record. Do not commit inside a repository. An unsuccessful multi-row operation must not silently commit partial changes.

## Query and write decisions

- Filters and sorting use allowlisted typed expressions. Escape literal wildcard searches. Reuse the same filtered scope for totals before pagination. At READ COMMITTED two statements can see different snapshots. For exact totals use an appropriate snapshot or one query.
- For small bounded pages offset is acceptable. For keysets use a stable unique tie-breaker such as (created_at, id), matching tuple predicate and index. Bind opaque cursors to tenant, filters, direction and sort. Validate size and types. Reauthorize every page.
- For bulk changes deduplicate bounded IDs, apply scope in SQL and compare RETURNING IDs with the requested set. Raise inside the transaction on mismatch. Populate tenant server-side on every insert.
- For get-or-create target a named unique constraint with PostgreSQL ON CONFLICT. Re-read only that scoped conflict. Propagate unrelated integrity errors. With savepoints verify SQLSTATE and constraint identity. Retry serialization failures only at the transaction boundary with bounded attempts.
- Soft deletion needs a restore permission, collision policy and explicit retention schedule. Hard deletion requires authorized scope and dependency review. Eager load bounded relationships with selectinload and tenant criteria. Check query counts.
- For Beanie with PyMongo Async, include tenant, visibility and version in the atomic document filter. Use explicit projections and allowlisted $set fields. Inspect matched count and use a transaction for multi-document invariants.

## Verification

With two tenants and multiple roles, exercise foreign IDs, forged selectors, mixed bulk IDs, count leakage, deleted relations, stale versions, cursor reuse and revocation. Force a late commit failure and confirm rollback and absence of a success response. See [database](database.md) for transaction and pool sizing.
