# FastAPI — Caching

Prescriptive Redis caching for FastAPI. Cache-aside pattern, typed invalidation, session storage.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Redis available?**
> "Is Redis in your stack?"

- Yes → follow all steps
- No → use in-memory caching only (see Step 8) — skip all Redis steps

**Q2 — What needs caching?**
> "What do you need to cache: individual resource lookups / list query results / computed values / user sessions / all of these?"

- Record answers — each has its own step below

**Q3 — Invalidation strategy?**
> "Is eventual consistency acceptable (TTL expires, stale data OK for a few minutes) or do you need immediate consistency (invalidate on every write)?"

- TTL only → shorter code, some staleness
- Event-driven → invalidate on write (recommended for user-facing data)

---

## Step 1 — Redis client (if not set up in setup.md)

In `app/core/database.py`:

```python
import redis.asyncio as aioredis
from app.core.config import settings

_redis_client: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            str(settings.redis_url),
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
    return _redis_client


async def close_redis() -> None:
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
```

Call `close_redis()` in the lifespan shutdown block.

---

## Steps 2–6 — scoped reads, writes and invalidation

Use a cache only when bounded staleness is acceptable. Resolve a current read grant before looking up data. Derive the scope fingerprint on the server from verified tenant, principal, permissions version and representation. Never use a bearer token as a key. Include normalized filters, ordering and cursor in list keys.

```python
import hashlib
import json

def session_key(session_id):
    return f"{settings.environment}:session:{hashlib.sha256(session_id.encode()).hexdigest()}"

def view_key(grant, generation, query):
    data = [grant.tenant_id.hex, grant.subject_id.hex, grant.policy_version,
            generation, query]
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return f"{settings.environment}:items:v1:{digest}"
```

### Service-owned write example

The following collaborators are application ports. In a dependency-owned transaction perform only the inner work and let the outbox deliver after commit. Never start a nested transaction to mimic a commit.

```python
async def rename_item(factory, principal, tenant, item_id, expected, dto):
    async with factory.begin() as db:
        grant = await require_editor(db, principal, tenant, lock_membership=True)
        changed = await rename(db, grant, item_id, expected, dto)
        if changed is None:
            raise NotFoundOrConflict()
        generation = await bump_collection_generation(db, grant.tenant_id)
        await append_invalidation(db, grant.tenant_id, item_id, generation)
    return changed
```

Increment the generation atomically in PostgreSQL for every affected collection, including changes to membership visibility. A publisher claims only committed events, expires old keys and retries idempotently by operation ID. For a simple disposable cache an explicit post-commit delete with bounded TTL may suffice. A failed delete cannot roll back a committed write.

### Cache-aside read sequence

1. Authorize on the primary. Read the current generation with the visibility scope. For strict read-your-writes use the primary directly.
2. Lookup `view_key` with a short timeout. Validate cached JSON with the response DTO. Treat missing, corrupt or unavailable optional data as a miss.
3. Fetch the scoped projection from the primary. Populate only that generation with a bounded TTL and jitter. A delayed old reader cannot repopulate a newer generation. Coalesce concurrent fills per scoped key.
4. Test an old read overlapping a write, rollback before commit, duplicate outbox delivery, changed role, concurrent tenants and Redis outage. Never fall back to anonymous access on an identity-store failure.

## Step 7 — Session storage

```python
# app/shared/sessions.py
import json
import uuid
import redis.asyncio as aioredis
from app.shared.cache_keys import session_key

_SESSION_TTL = 60 * 60 * 24 * 7  # 7 days


async def create_session(user_id: str, metadata: dict, redis: aioredis.Redis) -> str:
    session_id = str(uuid.uuid4())
    data = {"user_id": user_id, **metadata}
    await redis.set(session_key(session_id), json.dumps(data), ex=_SESSION_TTL)
    return session_id


async def get_session(session_id: str, redis: aioredis.Redis) -> dict | None:
    raw = await redis.get(session_key(session_id))
    if raw is None:
        return None
    return json.loads(raw)


async def refresh_session(session_id: str, redis: aioredis.Redis) -> bool:
    """Reset TTL — call on each authenticated request."""
    return bool(await redis.expire(session_key(session_id), _SESSION_TTL))


async def delete_session(session_id: str, redis: aioredis.Redis) -> None:
    """Call on logout."""
    await redis.delete(session_key(session_id))


async def rotate_session(
    old_session_id: str,
    user_id: str,
    metadata: dict,
    redis: aioredis.Redis,
) -> str:
    """Call on privilege escalation (e.g. MFA completion). Prevents session fixation."""
    await delete_session(old_session_id, redis)
    return await create_session(user_id, metadata, redis)
```

---

## Step 8 — In-memory caching (no Redis)

For simple cases where Redis is not available:

```python
# app/shared/cache.py (no-Redis version)
import asyncio
import time
from collections import OrderedDict
from typing import Any


class TTLCache:
    def __init__(self, maxsize: int = 1000, ttl: int = 300) -> None:
        self._store: OrderedDict[str, tuple[Any, float]] = OrderedDict()
        self._maxsize = maxsize
        self._ttl = ttl
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Any | None:
        async with self._lock:
            if key not in self._store:
                return None
            value, expires_at = self._store[key]
            if time.monotonic() > expires_at:
                del self._store[key]
                return None
            self._store.move_to_end(key)
            return value

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        async with self._lock:
            expires_at = time.monotonic() + (ttl or self._ttl)
            self._store[key] = (value, expires_at)
            self._store.move_to_end(key)
            if len(self._store) > self._maxsize:
                self._store.popitem(last=False)  # evict oldest

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)


_cache = TTLCache(maxsize=1000, ttl=300)
```

**Warning:** In-memory cache is not shared across multiple API workers/replicas. Use Redis for multi-process deployments.

---

## Step 9 — HTTP Cache-Control headers

```python
from fastapi import Response


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: uuid.UUID, response: Response, service: ServiceDep):
    user = await service.get_user(str(user_id))
    # Public, cacheable for 60s by CDN:
    response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=10"
    return user


# For authenticated endpoints — never cache:
@router.get("/me", response_model=UserResponse)
async def get_me(response: Response, current_user: CurrentUser):
    response.headers["Cache-Control"] = "no-store"
    return current_user
```

---

## Avoid

Never deserialize pickle from cache, log session IDs or share private results through an unscoped decorator.

## Checklist

- [ ] All cache keys use `{env}:{domain}:{id}` prefix — no dev/prod collisions
- [ ] Cache stores Pydantic models as JSON — no pickle
- [ ] Every cached resource has an explicit TTL — no unbounded keys
- [ ] Single resources invalidated after commit by generation or deletion
- [ ] List caches invalidated on any write to that domain
- [ ] Authenticated endpoint responses have `Cache-Control: no-store`
- [ ] Session rotation on privilege escalation (login, MFA)
- [ ] Session deleted on logout
- [ ] `[REDIS]` Redis client created as singleton — not reconnected per request
- [ ] `[REDIS]` `close_redis()` called in lifespan shutdown
- [ ] In-memory cache (if used) has a `maxsize` to prevent unbounded growth

## Consistency and failure gate

Cache only data for which stale reads are acceptable. Include tenant, resource version and all relevant authorization dimensions in cache keys; never use cache presence as authorization. Invalidate after durable commit; consider outbox-driven invalidation and versioned keys for races. Use TTL jitter, request coalescing, bounded memory and explicit Redis failure behavior. Security/session/rate-limit stores need a separate fail-closed or bounded-degradation policy; do not reuse best-effort cache behavior. Test concurrent read/write/invalidate, cache stampede, tenant isolation, eviction and Redis outage.
