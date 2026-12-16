# FastAPI — Database Setup & Patterns

Async database configuration for SQLAlchemy 2.0 (PostgreSQL), Beanie/PyMongo Async (MongoDB), and Redis. Run the **Intake** first.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Database engine**
> "Which database(s) does this service use?"

- PostgreSQL → use `[PG]` steps
- MongoDB → use `[MONGO]` steps
- Both → use both
- Neither → skip to Redis or health check section

**Q2 — Redis**
> "Does this service need Redis (for caching, sessions, rate limiting, or task queues)?"

- Yes → use `[REDIS]` steps
- No → skip `[REDIS]` steps

**Q3 — Read replica**
> "Does this service need a separate read replica for heavy read traffic?"

- Yes → use `[REPLICA]` steps
- No → skip

---

## Part 1 — [PG] PostgreSQL: Async Engine + Session

### app/core/database.py

```python
from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.core.config import settings

# Module-level singleton — created once at startup, never per-request
engine = create_async_engine(
    str(settings.database_url),
    pool_size=10,          # number of persistent connections
    max_overflow=20,       # extra connections allowed above pool_size
    pool_pre_ping=True,    # test connection health before use — catches stale connections
    pool_recycle=3600,     # recycle connections older than 1 hour
    echo=settings.debug,   # log all SQL in debug mode only
)

AsyncSessionFactory = async_sessionmaker(
    engine,
    expire_on_commit=False,   # don't expire objects after commit — avoids extra queries
    autocommit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        # session.close() is called automatically by async context manager
```

**Rules:**
- `engine` is a module-level singleton — never create a new engine per request
- `expire_on_commit=False` prevents extra SELECT queries after commit when you access object attributes
- `pool_pre_ping=True` is mandatory in production — without it, idle connections can go stale and raise errors
- Connection string must use `postgresql+asyncpg://` — the standard `postgresql://` is sync-only

### [REPLICA] Read replica routing

```python
# app/core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

write_engine = create_async_engine(str(settings.database_url), pool_size=10, max_overflow=20, pool_pre_ping=True)
read_engine = create_async_engine(str(settings.database_read_url), pool_size=20, max_overflow=40, pool_pre_ping=True)

WriteSessionFactory = async_sessionmaker(write_engine, expire_on_commit=False, autocommit=False, autoflush=False)
ReadSessionFactory = async_sessionmaker(read_engine, expire_on_commit=False, autocommit=False, autoflush=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with WriteSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_read_db() -> AsyncGenerator[AsyncSession, None]:
    async with ReadSessionFactory() as session:
        yield session
        # read sessions don't commit
```

Route reads by consistency requirements, not HTTP verb: authorization, immediate post-write reads and invariants may require primary. Use replicas only for lag-tolerant read-only operations.

---

## Part 2 — [PG] Transaction Patterns

### Default: session-per-request (auto-commit/rollback)

The `get_db` generator handles commit and rollback automatically. Use this for all single-operation endpoints.

```python
# In router — session commits on success, rolls back on any exception
@router.post("/", response_model=PostResponse, status_code=201)
async def create_post(data: PostCreate, service: ServiceDep):
    return await service.create_post(data)
```

### Manual transactions for multi-step operations

Use `session.begin()` when multiple repository calls must be atomic and you don't want partial commits if the second call fails.

```python
# app/features/orders/service.py
from sqlalchemy.ext.asyncio import AsyncSession


async def place_order(session: AsyncSession, data: OrderCreate) -> OrderResponse:
    async with session.begin():
        # Both operations commit together or both roll back
        order = await order_repo.create(session, data)
        await inventory_repo.decrement(session, data.product_id, data.quantity)
    return OrderResponse.model_validate(order)
```

### flush() vs commit()

```python
# flush() — sends SQL to DB within current transaction, but does NOT commit
# Use when: you need the DB-generated id/defaults before the transaction ends
await session.flush()       # object.id is now populated
await session.refresh(obj)  # re-read from DB to get server defaults

# commit() — finalises the transaction, releases the write lock
# The get_db() generator calls this for you — don't call it in repositories
await session.commit()  # only call directly when managing transactions manually
```

**Rule:** Repositories call `flush()` and `refresh()` after writes. They never call `commit()`. Transaction ownership belongs to an explicit unit of work or function-scoped get_db dependency; never commit after sending success.

### Savepoints (nested transactions)

```python
async with session.begin_nested() as savepoint:
    try:
        await risky_operation(session)
    except SomeRecoverableError:
        await savepoint.rollback()
        await fallback_operation(session)
```

---

## Part 3 — [PG] Alembic Workflow

### Initial setup (run once)

```bash
uv run alembic init migrations
```

Edit `alembic.ini` — remove the hardcoded URL line:
```ini
# sqlalchemy.url =    ← comment this out or delete it
```

Replace `migrations/env.py` entirely with the async version from `setup.md`.

### Daily workflow

```bash
# 1. Write or modify your SQLAlchemy model
# 2. Import the model in migrations/env.py (Alembic won't detect it otherwise)
# 3. Generate a migration
uv run alembic revision --autogenerate -m "add posts table"

# 4. ALWAYS review the generated file in migrations/versions/ before running
# Check: does it create/drop the right tables and columns?

# 5. Apply
uv run alembic upgrade head

# 6. Downgrade if needed
uv run alembic downgrade -1   # one step back
uv run alembic downgrade base  # all the way back
```

### Model import checklist for migrations/env.py

```python
# migrations/env.py — import every model, even if not directly used here
from app.features.users.model import User          # noqa: F401
from app.features.posts.model import Post, Tag     # noqa: F401
from app.features.orders.model import Order        # noqa: F401
# Add every new model here or Alembic won't generate its migration
```

### Rules
- Never edit a migration file that has already been applied to any shared environment (staging, production)
- If a migration was wrong, write a new corrective migration — don't edit the old one
- Run `alembic upgrade head` as part of container startup in production (or in CI deploy step)
- Keep migrations in source control — they are part of the deployment artifact

---

## Part 4 — [MONGO] PyMongo Async + Beanie

### Installation

```bash
uv add pymongo beanie  # verify compatible Beanie release
```

### app/core/database.py [MONGO]

```python
from pymongo import AsyncMongoClient
from beanie import init_beanie
from app.core.config import settings

_client: AsyncMongoClient | None = None


async def connect_db(document_models: list) -> None:
    global _client
    _client = AsyncMongoClient(
        settings.mongodb_url,
        maxPoolSize=20,
        minPoolSize=5,
    )
    await init_beanie(
        database=_client[settings.mongodb_db],
        document_models=document_models,
    )


async def close_db() -> None:
    if _client is not None:
        await _client.close()
```

### Register in lifespan (app/main.py) [MONGO]

```python
from app.features.users.model import User
from app.features.posts.model import Post

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db(document_models=[User, Post])  # list every document model
    yield
    await close_db()
```

### Beanie document model

```python
# app/features/users/model.py [MONGO]
from beanie import Document, Indexed
from pydantic import EmailStr, Field
from datetime import datetime, UTC


class User(Document):
    email: Indexed(EmailStr, unique=True)  # type: ignore[valid-type]
    hashed_password: str
    full_name: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "users"   # MongoDB collection name
        indexes = [
            [("email", 1)],      # ascending index on email
        ]
```

### Beanie querying

```python
# Find one
user = await User.find_one(User.email == email)

# Find many with filter
posts = await Post.find(Post.status == "published").sort("-created_at").limit(20).to_list()

# Count
total = await Post.find(Post.author_id == author_id).count()

# Update
await user.set({User.is_active: False})

# Delete
await user.delete()

# Aggregation
pipeline = [{"$match": {"status": "published"}}, {"$count": "total"}]
result = await Post.aggregate(pipeline).to_list()
```

---

## Part 5 — [REDIS] Redis Patterns

### Installation

```bash
uv add redis
```

### app/core/database.py [REDIS]

```python
import redis.asyncio as aioredis
from app.core.config import settings

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(
            str(settings.redis_url),
            encoding="utf-8",
            decode_responses=True,   # always return str, not bytes
            max_connections=20,
        )
    return _redis


async def close_redis() -> None:
    if _redis is not None:
        await _redis.aclose()
```

### Key naming convention

```
{domain}:{id}:{field}
```

Examples:
```
user:550e8400-e29b-41d4-a716-446655440000:profile
session:abc123def456
rate_limit:192.168.1.1:/api/users
```

Always namespace keys by domain — prevents collisions when multiple features share one Redis instance.

### Common operations

```python
redis = await get_redis()

# String — set with TTL
await redis.set("user:123:profile", json.dumps(user_data), ex=300)  # expires in 5 min

# Get — returns str or None (decode_responses=True)
raw = await redis.get("user:123:profile")
data = json.loads(raw) if raw else None

# Delete
await redis.delete("user:123:profile")

# Delete by pattern (use sparingly — O(N) scan)
async for key in redis.scan_iter(match="user:123:*", count=100):
    await redis.unlink(key)  # non-atomic best-effort cache cleanup, not security revocation

# Atomic increment (rate limiting, counters)
count = await redis.incr("rate_limit:192.168.1.1")
await redis.expire("rate_limit:192.168.1.1", 60)  # reset every 60s

# Check existence without fetching value
exists = await redis.exists("session:abc123")

# Hash (store multiple fields under one key)
await redis.hset("user:123:prefs", mapping={"theme": "dark", "locale": "en"})
prefs = await redis.hgetall("user:123:prefs")
```

### JSON serialisation helper

```python
# app/shared/cache.py
import json
from typing import Any
import redis.asyncio as aioredis


async def cache_get(redis: aioredis.Redis, key: str) -> Any | None:
    raw = await redis.get(key)
    return json.loads(raw) if raw else None


async def cache_set(redis: aioredis.Redis, key: str, value: Any, ttl: int = 300) -> None:
    await redis.set(key, json.dumps(value, default=str), ex=ttl)


async def cache_delete(redis: aioredis.Redis, key: str) -> None:
    await redis.delete(key)
```

---

## Part 6 — Health Check Endpoint

```python
# app/main.py — inside create_app()
from sqlalchemy import text

@app.get("/health")
async def health(
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],           # [PG]
    redis: Annotated[aioredis.Redis, Depends(get_redis)],   # [REDIS]
) -> dict:
    import logging
    logger = logging.getLogger(__name__)
    checks: dict[str, str] = {"status": "ok"}

    # [PG]
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        logger.error("Database health check failed", exc_info=e)
        checks["database"] = "error"
        checks["status"] = "degraded"

    # [REDIS]
    try:
        await redis.ping()
        checks["redis"] = "ok"
    except Exception as e:
        logger.error("Redis health check failed", exc_info=e)
        checks["redis"] = "error"
        checks["status"] = "degraded"

    return checks
```

---

## Part 7 — Lifespan wiring (complete)

```python
# app/main.py
@asynccontextmanager
async def lifespan(app: FastAPI):
    # [PG] engine is created at import time — no startup needed
    # [MONGO]
    # await connect_db(document_models=[User, Post])
    # [REDIS] redis client is lazy — no startup needed

    yield

    # [PG]
    await engine.dispose()
    # [MONGO]
    # await close_db()
    # [REDIS]
    # await close_redis()
```

---

## Anti-Patterns

```python
# WRONG — sync engine in async app
from sqlalchemy import create_engine
engine = create_engine("postgresql://...")  # blocks the event loop

# RIGHT
from sqlalchemy.ext.asyncio import create_async_engine
engine = create_async_engine("postgresql+asyncpg://...")


# WRONG — new engine per request
@router.get("/users")
async def list_users():
    engine = create_async_engine(settings.database_url)  # creates a new pool on every request
    ...

# RIGHT — module-level singleton in app/core/database.py


# WRONG — commit in repository
class UserRepository:
    async def create(self, user: User) -> User:
        self._db.add(user)
        await self._db.commit()  # session lifecycle belongs to get_db(), not here
        return user

# RIGHT — flush only, let get_db() commit
class UserRepository:
    async def create(self, **kwargs) -> User:
        user = User(**kwargs)
        self._db.add(user)
        await self._db.flush()
        await self._db.refresh(user)
        return user


# WRONG — lazy relationship access in async
user = await db.get(User, user_id)
posts = user.posts  # MissingGreenlet error — lazy load can't run in async context

# RIGHT — explicit eager load
from sqlalchemy.orm import selectinload
result = await db.execute(
    select(User).options(selectinload(User.posts)).where(User.id == user_id)
)
user = result.scalar_one_or_none()


# WRONG — string connection URL with sync driver
DATABASE_URL = "postgresql://user:pass@localhost/db"

# RIGHT
DATABASE_URL = "postgresql+asyncpg://user:pass@localhost/db"
```

---

## Checklist

- [ ] `[PG]` Engine created with `pool_pre_ping=True`, `expire_on_commit=False`
- [ ] `[PG]` `get_db()` commits on success, rolls back on exception
- [ ] `[PG]` Repositories call `flush()` + `refresh()`, never `commit()`
- [ ] `[PG]` All models imported in `migrations/env.py`
- [ ] `[PG]` Migrations reviewed before applying
- [ ] `[PG]` `alembic upgrade head` runs with no errors
- [ ] `[MONGO]` All document models registered in `init_beanie()`
- [ ] `[MONGO]` `connect_db` / `close_db` called in lifespan
- [ ] `[REDIS]` Keys follow `{domain}:{id}:{field}` convention
- [ ] `[REDIS]` All cached values have an explicit TTL
- [ ] `[REDIS]` `decode_responses=True` set on client
- [ ] `/health` returns `{"status": "ok"}` when DB and Redis are reachable
- [ ] `engine.dispose()` called in lifespan shutdown `[PG]`
- [ ] `uv run ruff check app/` and `uv run mypy app/` pass

## Production transaction and capacity gate

Use a single unit-of-work owner and commit before success (FastAPI ≥0.121.0: Depends(get_db, scope="function"), or explicit service commit). Roll back on exceptions and test late failures. Repositories flush but never roll back the entire caller transaction to handle an expected unique collision; use ON CONFLICT or savepoints. One AsyncSession per concurrent task. Set pool_size, max_overflow and pool_timeout using a total replica × process × (pool + overflow) budget, including workers, migrations and failover headroom. Validate read consistency, isolation levels, lock ordering and retryable serialization/deadlock errors. Use expand-contract migrations and rehearse backup restore/PITR. Motor is deprecated; use PyMongo Async and compatible Beanie. [SQLAlchemy async](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html), [MongoDB migration](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/).
