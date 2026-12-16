# FastAPI — Caching

Prescriptive Redis caching for FastAPI. Cache-aside pattern, typed invalidation, session storage.

---

## Intake — ask before starting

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

## Step 2 — Key naming convention

**Rule:** All cache keys follow `{env}:{domain}:{identifier}[:{subkey}]`.

```python
# app/shared/cache_keys.py
from app.core.config import settings


def _prefix(domain: str) -> str:
    return f"{settings.environment}:{domain}"


def user_key(user_id: str) -> str:
    return f"{_prefix('user')}:{user_id}"

def user_list_key(page: int, page_size: int, **filters) -> str:
    import hashlib, json
    param_hash = hashlib.md5(
        json.dumps({"page": page, "page_size": page_size, **filters}, sort_keys=True).encode()
    ).hexdigest()[:8]
    return f"{_prefix('user')}:list:{param_hash}"

def session_key(session_id: str) -> str:
    return f"{_prefix('session')}:{session_id}"
```

This prevents dev/staging/production keys colliding when sharing a Redis instance.

---

## Step 3 — Cache-aside pattern (single resource)

```python
# In service or dedicated cache layer:
import structlog
import redis.asyncio as aioredis
from app.shared.cache_keys import user_key

logger = structlog.get_logger()

_USER_TTL = 300  # 5 minutes


async def get_user_cached(
    user_id: str,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> UserResponse:
    key = user_key(user_id)

    # 1. Check cache
    cached = await redis.get(key)
    if cached:
        logger.debug("cache_hit", key=key)
        return UserResponse.model_validate_json(cached)

    # 2. Cache miss — fetch from DB
    logger.debug("cache_miss", key=key)
    user = await UserRepository(db).get_by_id(uuid.UUID(user_id))  # raises NotFoundError if missing
    response = UserResponse.model_validate(user)

    # 3. Store in cache
    await redis.set(key, response.model_dump_json(), ex=_USER_TTL)
    return response
```

**Rule:** Store Pydantic models as JSON (`model_dump_json()`). Never store with `pickle` — not portable, security risk.

---

## Step 4 — Cache invalidation on write

Delete the key after every successful write. Never update the cache on write (simpler consistency, avoids race conditions).

```python
async def update_user(
    self,
    user_id: str,
    data: UserUpdate,
    redis: aioredis.Redis,
) -> UserResponse:
    # 1. Write to DB first
    user = await self._repo.get_by_id(uuid.UUID(user_id))
    updated = await self._repo.update(user, **data.model_dump(exclude_none=True))

    # 2. Invalidate cache — delete, never update
    await redis.delete(user_key(user_id))

    response = UserResponse.model_validate(updated)
    return response


async def delete_user(self, user_id: str, redis: aioredis.Redis) -> None:
    user = await self._repo.get_by_id(uuid.UUID(user_id))
    await self._repo.delete(user)
    await redis.delete(user_key(user_id))
    # Invalidate any list caches for this domain
    await _invalidate_user_lists(redis)


async def _invalidate_user_lists(redis: aioredis.Redis) -> None:
    pattern = f"{settings.environment}:user:list:*"
    async for key in redis.scan_iter(pattern):
        await redis.delete(key)
```

---

## Step 5 — Cache decorator

For computed/derived values that don't need fine-grained invalidation:

```python
# app/shared/cache.py
import json
from collections.abc import Callable
from functools import wraps
from typing import Any
import redis.asyncio as aioredis
from app.core.database import get_redis


def cached(key_fn: Callable[..., str], ttl: int = 300):
    """Decorator for async functions that return JSON-serialisable results."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                redis: aioredis.Redis = await get_redis()
                cache_key = key_fn(*args, **kwargs)
                hit = await redis.get(cache_key)
                if hit:
                    return json.loads(hit)
            except Exception:
                return await func(*args, **kwargs)  # Redis down — fall through to source

            result = await func(*args, **kwargs)
            try:
                # Pydantic models serialise via model_dump_json(); plain dicts/primitives use json.dumps()
                serialised = result.model_dump_json() if hasattr(result, "model_dump_json") else json.dumps(result)
                await redis.set(cache_key, serialised, ex=ttl)
            except Exception:
                pass  # Cache write failure is non-fatal
            return result
        return wrapper
    return decorator


# Usage:
@cached(key_fn=lambda user_id: f"user_stats:{user_id}", ttl=120)
async def get_user_stats(user_id: str) -> dict:
    # expensive computation
    ...
```

---

## Step 6 — List / paginated result caching

```python
_LIST_TTL = 60  # 1 minute — lists go stale faster


async def list_users_cached(
    page: int,
    page_size: int,
    db: AsyncSession,
    redis: aioredis.Redis,
) -> UserList:
    key = user_list_key(page, page_size)
    cached = await redis.get(key)
    if cached:
        return UserList.model_validate_json(cached)

    users, total = await UserRepository(db).list(page, page_size)
    result = UserList(
        items=[UserResponse.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
    )
    await redis.set(key, result.model_dump_json(), ex=_LIST_TTL)
    return result
```

**Rule:** Invalidate all list keys for a domain whenever any resource in that domain is written (created, updated, deleted). Use `scan_iter` with a wildcard pattern.

---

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

## Anti-patterns

```python
# WRONG — caching sensitive per-user data under a shared key
await redis.set("users", json.dumps(all_users), ex=300)  # any request reads any user's data

# WRONG — pickle serialisation
import pickle
await redis.set(key, pickle.dumps(obj))  # not portable, RCE risk on untrusted data

# WRONG — updating cache on write (race condition)
user = await repo.update(user, ...)
await redis.set(user_key(user.id), user_response.model_dump_json())
# Between the DB write and cache write, another request can read stale data
# DELETE instead — let next read repopulate

# WRONG — no TTL
await redis.set(key, value)  # grows forever, stale forever

# WRONG — very long TTL with no invalidation
await redis.set(key, value, ex=60*60*24*30)  # 30-day cache, never invalidated on write

# RIGHT — delete on write, TTL as a safety net
await redis.delete(user_key(user_id))  # immediate invalidation
# TTL on the read-population is just a safety net for missed invalidations
```

---

## Checklist

- [ ] All cache keys use `{env}:{domain}:{id}` prefix — no dev/prod collisions
- [ ] Cache stores Pydantic models as JSON — no pickle
- [ ] Every cached resource has an explicit TTL — no unbounded keys
- [ ] Single resources invalidated (deleted) on update and delete
- [ ] List caches invalidated on any write to that domain
- [ ] Authenticated endpoint responses have `Cache-Control: no-store`
- [ ] Session rotation on privilege escalation (login, MFA)
- [ ] Session deleted on logout
- [ ] `[REDIS]` Redis client created as singleton — not reconnected per request
- [ ] `[REDIS]` `close_redis()` called in lifespan shutdown
- [ ] In-memory cache (if used) has a `maxsize` to prevent unbounded growth

## Consistency and failure gate

Cache only data for which stale reads are acceptable. Include tenant, resource version and all relevant authorization dimensions in cache keys; never use cache presence as authorization. Invalidate after durable commit; consider outbox-driven invalidation and versioned keys for races. Use TTL jitter, request coalescing, bounded memory and explicit Redis failure behavior. Security/session/rate-limit stores need a separate fail-closed or bounded-degradation policy; do not reuse best-effort cache behavior. Test concurrent read/write/invalidate, cache stampede, tenant isolation, eviction and Redis outage.
