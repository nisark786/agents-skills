# FastAPI — Performance Optimisation

Prescriptive performance guide. Address issues in the order listed — fix N+1 queries first, then pool tuning, then caching.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — PostgreSQL?**
> "Does this service use PostgreSQL with SQLAlchemy?"

- Yes → apply all `PG` tags (N+1, pool tuning, index advice)
- No → skip `PG` tags

**Q2 — Redis available?**
> "Is Redis in the stack?"

- Yes → use `REDIS` tags (caching, rate limiting)
- No → skip `REDIS` tags

**Q3 — What is slow?**
> "Is the issue slow queries, slow endpoints, high memory, or high CPU?"

- Slow queries → start at Step 1 (N+1) and Step 3 (indexes)
- Slow endpoints → start at Step 4 (async practices)
- High memory → start at Step 6 (pagination, streaming)
- High CPU → start at Step 5 (executors, profiling)

---

## Step 1 — Eliminate N+1 queries [PG]

N+1 is the most common FastAPI performance killer. Async SQLAlchemy makes it **raise an error** (not silently slow), which is good — it forces you to fix it.

### How it happens

```python
# WRONG — raises MissingGreenlet in async context:
result = await session.execute(select(User))
users = result.scalars().all()
for user in users:
    print(user.posts)   # lazy load — MissingGreenlet error in async
```

### Fix: selectinload for one-to-many

```python
from sqlalchemy.orm import selectinload

# RIGHT — single IN query for all posts:
result = await session.execute(
    select(User).options(selectinload(User.posts))
)
users = result.scalars().all()
```

`selectinload` issues one `SELECT ... WHERE user_id IN (...)` — not N separate queries.

### Fix: joinedload for many-to-one

```python
from sqlalchemy.orm import joinedload

# RIGHT — LEFT OUTER JOIN, one query total:
result = await session.execute(
    select(Post).options(joinedload(Post.author))
)
```

Use `joinedload` when each row has exactly one related object (FK relationship).  
Use `selectinload` when each row may have many related objects.

### Enforce eager loading on all relationships

```python
# In every SQLAlchemy model — prevents accidental lazy loads:
class User(BaseModel):
    __tablename__ = "users"
    posts: Mapped[list["Post"]] = relationship(
        "Post",
        back_populates="author",
        lazy="raise",   # raises if accessed without eager load — catches bugs early
    )
```

**Rule:** Set `lazy="raise"` on all relationships. If a test raises `sqlalchemy.exc.InvalidRequestError: 'User.posts' is not available due to lazy='raise'`, add `selectinload` to the query.

---

## Step 2 — Connection pool tuning [PG]

Default SQLAlchemy pool settings are too conservative for a production API. Set these in `app/core/database.py`:

```python
engine = create_async_engine(
    str(settings.database_url),
    pool_size=10,          # persistent connections kept open
    max_overflow=20,       # additional burst connections (total max: 30)
    pool_pre_ping=True,    # test connection health before checkout (prevents stale conn errors)
    pool_recycle=3600,     # recycle connections older than 1 hour
    pool_timeout=30,       # raise after 30s waiting for a connection
    echo=settings.debug,
)
```

### Sizing guidelines

| Deployment | `pool_size` | `max_overflow` |
|-----------|------------|---------------|
| Single instance, low traffic | 5 | 10 |
| Single instance, production | 10 | 20 |
| Multiple instances (k8s/ECS) | 5 per pod | 10 per pod |
| PgBouncer in front | 2–5 | 5 |

**Rule:** Total connections = `(pool_size + max_overflow) × number_of_instances`. Never exceed Postgres `max_connections` (default 100). Use PgBouncer for > 3 instances.

### Monitor the pool

```python
# Add to /health or /metrics endpoint
from sqlalchemy import pool as sa_pool

@app.get("/metrics", include_in_schema=False)
async def metrics():
    status = engine.pool.status()
    return {
        "pool_size": engine.pool.size(),
        "checked_out": engine.pool.checkedout(),
        "overflow": engine.pool.overflow(),
        "checked_in": engine.pool.checkedin(),
    }
```

Alert if `checked_out + overflow` approaches `pool_size + max_overflow`.

---

## Step 3 — Index strategy [PG]

### Always index

```python
# FK columns — always indexed:
author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)

# Search columns:
email: Mapped[str] = mapped_column(String(255), unique=True, index=True)

# Sort columns used in list endpoints:
created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
```

### Composite index for keyset pagination

Offset pagination (`LIMIT 20 OFFSET 1000`) is slow on large tables — use keyset:

```python
from sqlalchemy import Index

class Post(BaseModel):
    __tablename__ = "posts"
    __table_args__ = (
        Index("ix_posts_created_at_id", "created_at", "id"),  # covering index for keyset
    )
```

Keyset query in repository:

```python
async def list_after(
    self, after_created_at: datetime, after_id: uuid.UUID, limit: int = 20
) -> list[Post]:
    result = await self._db.execute(
        select(Post)
        .where(
            or_(
                Post.created_at < after_created_at,
                and_(Post.created_at == after_created_at, Post.id < after_id),
            )
        )
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit)
    )
    return result.scalars().all()
```

### Find slow queries

```sql
-- In psql: show queries > 500ms
SELECT query, calls, mean_exec_time, total_exec_time
FROM pg_stat_statements
ORDER BY mean_exec_time DESC
LIMIT 20;
```

```bash
# Enable pg_stat_statements in postgresql.conf:
# shared_preload_libraries = 'pg_stat_statements'
```

---

## Step 4 — Async best practices

### Never block the event loop

```python
# WRONG — blocks all concurrent requests:
import time
@app.get("/slow")
async def slow():
    time.sleep(2)          # sync sleep blocks everything
    with open("big.csv") as f:   # sync file I/O blocks
        data = f.read()
    return data

# RIGHT — offload blocking work to thread pool:
import asyncio
@app.get("/fast")
async def fast():
    loop = asyncio.get_running_loop()
    data = await loop.run_in_executor(None, read_big_file, "big.csv")
    return data

def read_big_file(path: str) -> str:
    with open(path) as f:
        return f.read()
```

### Parallelise independent DB calls

```python
# WRONG — sequential: 3 queries, 3× latency:
user = await user_repo.get(user_id)
posts = await post_repo.list_by_user(user_id)
stats = await stats_repo.get(user_id)

# WRONG — parallel but sharing one AsyncSession (not safe for concurrent use):
user, posts, stats = await asyncio.gather(
    user_repo.get(user_id),          # all three repos share the same `db` session
    post_repo.list_by_user(user_id),
    stats_repo.get(user_id),
)

# RIGHT — parallel with one independent session per coroutine:
from app.core.database import AsyncSessionFactory

async with (
    AsyncSessionFactory() as db1,
    AsyncSessionFactory() as db2,
    AsyncSessionFactory() as db3,
):
    user, posts, stats = await asyncio.gather(
        UserRepository(db1).get(user_id),
        PostRepository(db2).list_by_user(user_id),
        StatsRepository(db3).get(user_id),
    )
```

**Rule:** `asyncio.gather()` on 2–10 independent DB queries — each coroutine must use its own `AsyncSession`. A single session is not safe for concurrent use.

### Never `time.sleep()` in async code

```python
# WRONG:
time.sleep(1)

# RIGHT:
await asyncio.sleep(1)
```

---

## Step 5 — CPU-bound work

For image processing, PDF generation, data transformations: offload to `ProcessPoolExecutor`.

```python
from concurrent.futures import ProcessPoolExecutor
import asyncio

_executor = ProcessPoolExecutor(max_workers=4)


@app.get("/export")
async def export_csv(db: DbSession):
    rows = await db.execute(select(Order))
    data = rows.scalars().all()

    loop = asyncio.get_running_loop()
    csv_bytes = await loop.run_in_executor(_executor, generate_csv, data)

    return Response(content=csv_bytes, media_type="text/csv")


def generate_csv(rows) -> bytes:
    # CPU-bound work runs in a separate process
    import csv, io
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow([row.id, row.amount])
    return buf.getvalue().encode()
```

### Profile with pyinstrument

```bash
uv add --dev pyinstrument
```

```python
# app/core/profiling.py — only active when DEBUG=true and ?profile=1 is in URL
from pyinstrument import Profiler
from fastapi import Request, Response
from app.core.config import settings


async def profiling_middleware(request: Request, call_next):
    if not settings.debug or "profile" not in request.query_params:
        return await call_next(request)

    profiler = Profiler(async_mode="enabled")
    with profiler:
        response = await call_next(request)
    profiler.print()
    return response
```

```python
# In main.py — only add in development:
if settings.debug:
    from app.core.profiling import profiling_middleware
    app.middleware("http")(profiling_middleware)
```

Usage: `GET /users/?profile=1` prints a flame graph to stdout.

---

## Step 6 — Response optimisation

### Paginate all list endpoints — never return unbounded results

```python
# WRONG — returns entire table:
result = await session.execute(select(User))
return result.scalars().all()

# RIGHT — always paginate:
result = await session.execute(
    select(User).offset(offset).limit(page_size)
)
```

### PATCH endpoints: exclude unset fields

```python
@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    service: ServiceDep,
    # response_model_exclude_unset strips fields not set by caller:
) -> UserResponse:
    return await service.update_user(user_id, data)

# In the router definition:
router = APIRouter(route_class=APIRoute)
# Or per-endpoint:
@router.patch("/{user_id}", response_model=UserResponse, response_model_exclude_unset=True)
```

### GZip compression for large responses

```python
# In main.py:
from fastapi.middleware.gzip import GZipMiddleware
app.add_middleware(GZipMiddleware, minimum_size=1000)  # compress responses > 1KB
```

### Cache-Control headers for public endpoints [REDIS]

```python
from fastapi import Response

@router.get("/public/stats")
async def public_stats(response: Response):
    response.headers["Cache-Control"] = "public, max-age=60"
    # ... fetch stats
```

**Rule:** Never set `Cache-Control: public` on authenticated or personalised endpoints.

---

## Step 7 — Streaming large responses

```python
from fastapi.responses import StreamingResponse
import asyncio


@router.get("/export/users")
async def export_users(db: DbSession):
    async def generate():
        yield "id,email,full_name\n"
        result = await db.stream(select(User).execution_options(stream_results=True))
        async for row in result.scalars():
            yield f"{row.id},{row.email},{row.full_name}\n"

    return StreamingResponse(generate(), media_type="text/csv")
```

Use streaming for exports > 10 MB. Never buffer large datasets in memory.

---

## Anti-patterns

| Wrong | Right |
|-------|-------|
| Lazy relationships in async (`lazy="select"`) | `lazy="raise"` on all relationships |
| `len(result.all())` for counts | `select(func.count()).select_from(Model)` |
| Sequential `await repo.get()` calls | `asyncio.gather()` for independent calls |
| `time.sleep()` in async handler | `await asyncio.sleep()` |
| `SELECT *` in bulk queries | Select explicit columns |
| Unbounded `select(Model)` without `.limit()` | Always paginate |
| New DB engine per request | Module-level singleton engine |
| CPU work in async handler | `loop.run_in_executor()` with `ProcessPoolExecutor` |

---

## Checklist

- [ ] `[PG]` All relationships set `lazy="raise"` — no silent lazy loads
- [ ] `[PG]` All one-to-many loads use `selectinload`, many-to-one use `joinedload`
- [ ] `[PG]` `pool_pre_ping=True` on engine
- [ ] `[PG]` Pool size tuned for instance count vs Postgres `max_connections`
- [ ] `[PG]` FK columns have `index=True`
- [ ] All list endpoints paginated — no unbounded `select(Model)`
- [ ] No `time.sleep()` in async handlers — use `await asyncio.sleep()`
- [ ] No sync file I/O or CPU work in async handlers — use `run_in_executor`
- [ ] `GZipMiddleware` added for large response endpoints
- [ ] `[REDIS]` Cache-Control headers on public, cacheable endpoints
- [ ] Profiler middleware installed (debug-only) and verified
- [ ] No N+1 errors in test suite (they raise `MissingGreenlet` — treat as test failures)

## Production measurement gate

Baseline p50/p95/p99 latency, throughput, saturation, error rate, memory and database connections under representative workload. Define an SLO and connection budget across replicas, workers and overflow before changing concurrency. Separate IO concurrency from CPU work: thread offload helps blocking IO, CPU-bound Python generally needs a process pool or native code that releases the GIL; benchmark free-threaded Python only with compatible dependencies. Bound fan-out, enforce timeouts, preserve cancellation and test slow dependencies. Profile before adding caches, indexes or services.
