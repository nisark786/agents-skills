# FastAPI — Background Tasks

For new workloads choose by recovery needs. Use in-process tasks only when loss on restart is acceptable. For modest durable work consider a PostgreSQL queue with bounded leases. Compare Celery for distributed jobs and Temporal for long-running workflows with compensation. Evaluate async workers against maintenance, throughput, redelivery and operational cost. [ARQ](https://github.com/python-arq/arq) is maintenance-only. Its sections apply exclusively to existing systems. Plan a replay-safe migration before replacement.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Task complexity**
> "What kind of background processing do you need?"

- Simple fire-and-forget (send email after response, no retry needed) → use `[BG_SIMPLE]` tags
- Existing ARQ deployment only → use `[BG_ARQ]` tags
- Heavy / existing team Celery experience → use `[BG_CELERY]` tags

**Q2 — Scheduled / cron jobs**
> "Do you need recurring scheduled tasks (e.g. daily reports, cleanup jobs)?"

- Yes → use `[CRON]` tags
- No → skip `[CRON]` tags

**Q3 — Job progress visibility**
> "Do you need to track job status and report progress back to the client?"

- Yes → use `[PROGRESS]` tags
- No → skip `[PROGRESS]` tags

---

## Step 1 — Install dependencies

```bash
# [BG_ARQ]
uv sync --locked  # existing ARQ deployment

# [BG_CELERY]
uv add "celery[redis]" flower

# No install needed for [BG_SIMPLE] — built into FastAPI
```

---

## Step 2 — [BG_SIMPLE] FastAPI BackgroundTasks

Built-in, no extra infrastructure. Runs in the same process after the response is sent.

```python
# app/features/users/router.py
from fastapi import BackgroundTasks

@router.post("/", response_model=UserResponse, status_code=201)
async def create_user(
    data: UserCreate,
    background_tasks: BackgroundTasks,
    service: ServiceDep,
):
    user = await service.create_user(data)
    # Queued — runs after response is sent, same process
    background_tasks.add_task(send_welcome_email, user.email, user.full_name)
    return user


# app/shared/email.py
import structlog

logger = structlog.get_logger()


async def send_welcome_email(to: str, full_name: str) -> None:
    try:
        # Replace with real email client (sendgrid, resend, etc.)
        logger.info("sending_welcome_email", to=to)
        # await email_client.send(to=to, subject="Welcome!", body=f"Hi {full_name}!")
    except Exception:
        logger.error("welcome_email_failed", to=to, exc_info=True)
        # Do NOT re-raise — BackgroundTasks has no retry mechanism
```

**When to use `BackgroundTasks`:**
- Non-critical side effects (analytics events, welcome emails)
- Fast operations (< 1-2s)
- Acceptable to lose on process restart

**When NOT to use:**
- Operations that must succeed (payment processing, inventory updates)
- Long-running work (file processing, video encoding)
- Anything needing retries

---

## Step 3 — [BG_ARQ] ARQ worker setup

ARQ is async-native, Redis-backed, with retries and scheduling.

Create `app/workers/` directory:
```bash
mkdir -p app/workers
touch app/workers/__init__.py app/workers/tasks.py
```

Create `app/workers/tasks.py`:

```python
import structlog
from arq import func
from arq.connections import RedisSettings
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionFactory

logger = structlog.get_logger()


# --- Task functions ---
# Each task receives `ctx` as first argument (ARQ worker context)

async def send_email(ctx: dict, to: str, subject: str, body: str) -> None:
    logger.info("task_send_email", to=to, subject=subject)
    # await email_client.send(to=to, subject=subject, body=body)


async def process_file(ctx: dict, file_key: str, user_id: str) -> dict:
    logger.info("task_process_file", file_key=file_key, user_id=user_id)
    async with ctx["session_factory"]() as db:
        async with db.begin():
            # Perform bounded DB work; keep slow external I/O outside the transaction.
            result = {"processed": True, "key": file_key}
    return result


# --- Worker lifecycle ---

async def startup(ctx: dict) -> None:
    ctx["session_factory"] = AsyncSessionFactory  # share factory, never session
    logger.info("arq_worker_started")


async def shutdown(ctx: dict) -> None:
    # Close worker-owned engine/clients here; per-job sessions close in context managers.
    logger.info("arq_worker_stopped")


# --- Worker settings ---

class WorkerSettings:
    functions = [
        func(send_email, timeout=30),
        func(process_file, timeout=120),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(str(settings.redis_url))
    max_jobs = 10
    job_timeout = 300        # default timeout per job (seconds)
    keep_result = 3600       # keep job result for 1 hour
    retry_jobs = True
    max_tries = 3            # retry up to 3 times on failure
```

---

## Step 4 — Enqueue safely from API

For work coupled to a database write, insert an outbox row in the same unit of work as the business record. The endpoint returns only after commit; a separate publisher claims committed rows using bounded leases, publishes the stable operation ID, and records delivery. Consumers deduplicate by operation ID. Never enqueue a welcome-email job inside an uncommitted user creation transaction.

Application-specific pseudocode:
- Begin transaction; create user; insert outbox event with unique operation ID and minimal payload; commit.
- Publisher claims available events, commits claim, sends to queue with stable job ID, records success or retry using ownership token.
- Worker uses per-job session and durable deduplication; external provider idempotency or reconciliation is mandatory.

For standalone jobs unrelated to a database write, enqueue directly only after authorization, quota and input validation; handle queue failure explicitly. Own the ARQ pool in application lifespan, not a lazy unsynchronized global. For user-visible job status, persist owner and tenant and authorize status lookup; a random job ID is not a permission boundary.

---

## Step 5 — Authorized job submission and status

Do not expose raw queue metadata or results. Create an application-owned job record with opaque ID, tenant, owner, operation ID and bounded public status. Authorize the input file by resource ID, enforce quota and persist the job plus outbox event atomically. Return 202 only after durable commit. A status endpoint MUST authenticate and query by authorized tenant and owner (or explicit delegated permission), then return a minimal DTO; unknown and unauthorized IDs use the same non-disclosing response. Results are separate authorized resources. Never accept arbitrary object-store keys or use the queue job ID as a capability.

Test anonymous and cross-tenant lookup, unauthorized file submission, worker failure, replay, queue outage and response-field redaction.

---

## Step 6 — [BG_ARQ] [CRON] Scheduled jobs

```python
# app/workers/tasks.py — add cron tasks and update WorkerSettings

from arq.cron import cron


async def daily_report(ctx: dict) -> None:
    logger.info("running_daily_report")
    # generate and send report


async def cleanup_expired_sessions(ctx: dict) -> None:
    logger.info("cleaning_expired_sessions")
    # scan and delete expired session keys


class WorkerSettings:
    functions = [
        func(send_email, timeout=30),
        func(process_file, timeout=120),
    ]
    cron_jobs = [
        cron(daily_report, hour=8, minute=0),         # 08:00 UTC daily
        cron(cleanup_expired_sessions, minute=0),      # top of every hour
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(str(settings.redis_url))
    max_jobs = 10
    job_timeout = 300
    keep_result = 3600
    retry_jobs = True
    max_tries = 3
```

---

## Step 7 — [BG_CELERY] Celery + Redis

```python
# app/workers/celery_app.py
from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "tasks",
    broker=str(settings.redis_url),
    backend=str(settings.redis_url),
    include=["app.workers.celery_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,          # only ack after task completes — safer on worker crash
    worker_prefetch_multiplier=1, # one task at a time per worker process
)
```

```python
# app/workers/celery_tasks.py
import structlog
from app.workers.celery_app import celery_app

logger = structlog.get_logger()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_task(self, to: str, subject: str, body: str) -> dict:
    try:
        logger.info("celery_send_email", to=to)
        # email_client.send(to=to, subject=subject, body=body)
        return {"sent": True}
    except Exception as exc:
        logger.error("celery_send_email_failed", to=to, exc_info=True)
        raise self.retry(exc=exc)
```

Enqueue from FastAPI:
```python
from app.workers.celery_tasks import send_email_task

# Note: .delay() is sync — use apply_async for more control
send_email_task.delay(to=user.email, subject="Welcome!", body="...")
```

Run worker:
```bash
uv run celery -A app.workers.celery_app.celery_app worker --loglevel=info
# Monitor with Flower:
uv run celery -A app.workers.celery_app.celery_app flower
```

---

## Step 8 — Run the ARQ worker

```bash
# Development
uv run arq app.workers.tasks.WorkerSettings

# Production (Docker Compose) — add to docker-compose.yml:
```

```yaml
  worker:
    build: .
    command: uv run arq app.workers.tasks.WorkerSettings
    env_file: .env
    depends_on:
      redis:
        condition: service_healthy
      db:
        condition: service_healthy
    restart: unless-stopped
```

---

## Step 9 — Durable idempotency and recovery

A Redis SET NX EX lock is only a temporary lease; it cannot prove successful completion. A crash after acquiring it can suppress retries; a crash after an external side effect can cause duplication. Use a durable operation ID and unique database constraint, transactional inbox/outbox and explicit job state (pending, running, succeeded, retryable, dead-letter). Insert the business change and outbox event in the same transaction; publish after commit with recoverable claims and bounded leases. Never acknowledge completion before durable state is committed.

For external side effects, reuse a provider-supported idempotency key across retries; if the provider does not support it, document reconciliation and uncertain outcomes. Use ownership tokens/fencing for renewable leases; release only your own lease. Recover expired leases, bound concurrency, use exponential backoff with jitter and a retry budget. Avoid promises of exactly-once external effects. Test crash before/after send, concurrent redelivery, lost acknowledgments and provider timeout.

Use per-job database sessions. Do not pass an ORM object or request session into a job. For a queue producer coupled to a database write, replace the illustrative immediate enqueue with an outbox. Evaluate ARQ/Celery or a durable workflow engine by recovery requirements and maintenance status.

---

## Anti-patterns

```python
# WRONG — BackgroundTasks for critical work
background_tasks.add_task(process_payment, amount=99.99)
# If the process restarts before this runs, the payment is lost

# WRONG — sharing a DB session between request and background task
@router.post("/")
async def create(data: ..., db: DbSession, background_tasks: BackgroundTasks):
    background_tasks.add_task(some_task, db)  # db session will be closed by the time task runs

# RIGHT — create a new session inside the task
async def some_task() -> None:
    async with AsyncSessionFactory() as db:
        # do work with fresh session

# WRONG — non-idempotent task (double-charges on retry)
async def charge_card(ctx, user_id, amount):
    await stripe.charge(user_id=user_id, amount=amount)  # retried = double charge

# RIGHT — idempotency key
async def charge_card(ctx, user_id, amount, idempotency_key):
    await stripe.charge(
        user_id=user_id, amount=amount,
        idempotency_key=idempotency_key  # Stripe deduplicates on this key
    )

# WRONG — blocking sync code in async task
async def process_image(ctx, path):
    result = image_lib.compress(path)  # CPU-bound sync call blocks the event loop

# RIGHT — run in executor
import asyncio
async def process_image(ctx, path):
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, image_lib.compress, path)
```

---

## Checklist

- [ ] `[BG_SIMPLE]` `BackgroundTasks` used only for non-critical, fast, fire-and-forget work
- [ ] `[BG_ARQ]` ARQ pool created as singleton — not reconnected per request
- [ ] `[BG_ARQ]` Worker hooks own shared factory/pool; every job creates and closes its own session
- [ ] `[BG_ARQ]` `max_tries = 3` configured — tasks retry on failure
- [ ] `[BG_ARQ]` Worker runs as separate Docker Compose service
- [ ] `[BG_CELERY]` `task_acks_late = True` — prevents job loss on worker crash
- [ ] `[CRON]` Scheduled tasks use UTC times
- [ ] All DB-writing tasks are idempotent — safe to run multiple times
- [ ] No DB session shared between requests, jobs or concurrent tasks
- [ ] CPU-bound work uses `run_in_executor` — does not block the event loop
- [ ] `[PROGRESS]` Enqueue returns `job_id` with 202 status — client polls for result
