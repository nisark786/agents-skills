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

### Choose one owner before the first query

- **Dependency owns the transaction.** On FastAPI 0.121+ bind the generator with `Depends(get_db, scope="function")`. Use this same session for membership checks and all related writes. Propagate failures to the owner. A second `session.begin()` after an authentication query can conflict with SQLAlchemy autobegin. Do not open another outer transaction or explicitly commit in that service.
- **Service owns the transaction.** Inject a session factory instead of an already active session. This works when the service must observe commit errors directly. Keep the route free of a second commit. Here the injected ports enforce tenant predicates and a conditional inventory decrement that raises on insufficient stock.

```python
async def place_order(factory, actor, data, orders, inventory):
    async with factory.begin() as session:
        grant = await require_order_grant(session, actor, data.tenant_id)
        await inventory.reserve(session, grant, data.product_id, data.quantity)
        order = await orders.create(session, grant, data)
        await session.flush()
        result = OrderResponse.model_validate(order)
    return result
```

Never convert a failed operation into a normal return inside a committing context. Map the exception after rollback. Test a late constraint failure and verify the client receives no success.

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

Use `flush()` when generated values or early constraint checks are needed. Refresh only fields that need reloading. Repositories never call `commit()`. Transaction ownership belongs to an explicit unit of work or function-scoped get_db dependency; never commit after sending success.

### Savepoints (nested transactions)

Flush pending outer work before the savepoint. Only catch a classified recoverable failure outside its context. Propagate unrelated failures to the outer owner. [SQLAlchemy transaction lifecycle](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html)

```python
try:
    async with session.begin_nested():
        await risky_operation(session)
        await session.flush()
except SomeRecoverableError:
    # Savepoint has exited. The outer transaction remains usable.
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
# Rehearse reversals only on disposable copies after checking data loss.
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
test:public:catalog:v1
```

Use [scoped cache keys](caching.md) for private records and lists. Avoid raw identifiers, IP addresses and credentials in keys or logs. Store only a bounded public projection in this example.

```python
key = f"{settings.environment}:public:catalog:v1"
await redis.set(key, public_catalog.model_dump_json(), ex=300)
raw = await redis.get(key)
catalog = CatalogResponse.model_validate_json(raw) if raw else None
```

After a durable write, expire the affected generation. For limits requiring atomic increment and expiration use the project's tested rate limiter, not two independent network calls.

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

## Part 6 — Health and readiness

Use a cheap liveness endpoint with no external calls. Probe only critical dependencies for readiness. Give probes independent short deadlines. Use a dedicated connection so a failed probe never commits a request transaction. This example assumes Postgres is required and Redis is a disposable cache. Add a bounded identity-store check if serving requests requires it.

```python
import asyncio
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

@app.get("/health")
async def live():
    return {"status": "ok"}

@app.get("/ready")
async def ready():
    try:
        async with asyncio.timeout(2):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
    except (TimeoutError, OSError, SQLAlchemyError):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})
```

Expose detailed component failures only through protected telemetry. Test unavailable and recovering services.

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
- [ ] `[PG]` Only the selected owner commits. Flush or refresh when needed
- [ ] `[PG]` All models imported in `migrations/env.py`
- [ ] `[PG]` Migrations reviewed before applying
- [ ] `[PG]` `alembic upgrade head` runs with no errors
- [ ] `[MONGO]` All document models registered in `init_beanie()`
- [ ] `[MONGO]` `connect_db` / `close_db` called in lifespan
- [ ] `[REDIS]` Keys follow environment, visibility and version boundaries
- [ ] `[REDIS]` All cached values have an explicit TTL
- [ ] `[REDIS]` `decode_responses=True` set on client
- [ ] `/health` stays responsive and `/ready` fails if a required dependency is down
- [ ] `engine.dispose()` called in lifespan shutdown `[PG]`
- [ ] `uv run ruff check app/` and `uv run mypy app/` pass

## Production transaction and capacity gate

Use a single unit-of-work owner and commit before success (FastAPI ≥0.121.0: Depends(get_db, scope="function"), or explicit service commit). Roll back on exceptions and test late failures. Repositories flush but never roll back the entire caller transaction to handle an expected unique collision; use ON CONFLICT or savepoints. One AsyncSession per concurrent task. Set pool_size, max_overflow and pool_timeout using a total replica × process × (pool + overflow) budget, including workers, migrations and failover headroom. Validate read consistency, isolation levels, lock ordering and retryable serialization/deadlock errors. Use expand-contract migrations and rehearse backup restore/PITR. Motor is deprecated; use PyMongo Async and compatible Beanie. [SQLAlchemy async](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html), [MongoDB migration](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/).
