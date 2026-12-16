# FastAPI — Project Setup

Prescriptive scaffold for a production FastAPI backend. Run the **Intake** first — answers drive every conditional step below.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — Service shape**
> "Is this a monolith API (one codebase, many features), a microservice (single domain, small and focused), or a platform API (public-facing, versioned `/api/v1/`)?"

- Monolith → use `A` tags below
- Microservice → use `B` tags below
- Platform API → use `C` tags below (same as Monolith + versioned prefix)

**Q2 — Database**
> "What database will you use?"

- PostgreSQL → use `PG` tags
- PostgreSQL + Redis → use `PG` + `REDIS` tags
- MongoDB → use `MONGO` tags
- None (proxy / no persistence) → skip all `PG`, `MONGO`, `REDIS` steps

**Q3 — Authentication**
> "What authentication does this service need?"

- JWT self-hosted (most common) → use `JWT` tags
- JWT + Google/GitHub OAuth → use `JWT` + `OAUTH` tags
- API key only (service-to-service) → use `APIKEY` tags
- Public data only → document anonymous access. Internal services still require a trust boundary.

**Q4 — API versioning**
> "Do you need `/api/v1/` versioned routing from day one?"

- Yes → use `VER` tags
- No → skip `VER` tags

**Q5 — Background tasks**
> "Do you need background task processing?"

- Simple (fire-and-forget, no retries needed) → use `BG_SIMPLE` tags
- Existing ARQ installation only → use `BG_ARQ` tags
- Heavy (existing Celery team) → use `BG_CELERY` tags
- No → skip all `BG_*` tags

**Q6 — Multi-tenancy**
> "Does the app isolate data per organisation or tenant?"

- Yes → use `TENANT` tags
- No → skip `TENANT` tags

**Q7 — Deployment target**
> "Where will this be deployed?"

- Docker / VPS → use `DOCKER` tags
- Railway or Render → use `DOCKER` tags (no compose needed — note in step)
- AWS ECS / GCP Cloud Run → use `DOCKER` + `CLOUDRUN` tags
- Serverless (Lambda/Mangum) → use `SERVERLESS` tags

---

## Step 1 — Bootstrap with uv

```bash
# Install uv if not present
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create project
uv init my-api
cd my-api

# Create virtual environment
uv venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Core dependencies — always
uv add 'fastapi>=0.121.0' uvicorn[standard] pydantic pydantic-settings

# [PG] PostgreSQL
uv add 'sqlalchemy[asyncio]>=2,<3' asyncpg alembic

# [REDIS] Redis
uv add redis

# [MONGO] MongoDB
uv add pymongo beanie  # verify Beanie supports PyMongo Async

# [JWT] Auth
uv add 'pyjwt[crypto]' 'pwdlib[argon2]'

# [OAUTH] OAuth2
uv add authlib httpx

# [APIKEY] API key auth — no extra deps needed

# [BG_ARQ] Existing deployments only, retain reviewed lock
uv sync --locked

# [BG_CELERY] Celery
uv add celery[redis] flower

# Dev dependencies — always
uv add --dev pytest pytest-asyncio httpx ruff mypy
# When using EmailStr:
uv add 'pydantic[email]'

# [PG] Dev: DB testing
uv add --dev pytest-asyncio anyio
```

**Checkpoint:** `uv run python -c "import fastapi; print(fastapi.__version__)"` prints a version.

---

## Step 2 — Folder structure

### [A] [C] Monolith / Platform API

For a new project create only directories and modules required by the chosen feature. Skip optional adapters and preserve existing files.

```bash
mkdir -p app/core app/shared app/features/users
mkdir -p migrations tests/features/users

touch app/__init__.py
touch app/main.py
touch app/core/__init__.py
touch app/core/config.py
touch app/core/logging.py

# [PG] [MONGO]
touch app/core/database.py

# [JWT] [OAUTH] [APIKEY]
touch app/core/security.py

touch app/shared/__init__.py
touch app/shared/base_model.py    # [PG] [MONGO] only
touch app/shared/pagination.py
touch app/shared/exceptions.py
touch app/shared/dependencies.py

touch app/features/__init__.py
touch app/features/users/__init__.py
touch app/features/users/model.py
touch app/features/users/schema.py
touch app/features/users/router.py
touch app/features/users/service.py
touch app/features/users/repository.py

touch tests/__init__.py
touch tests/conftest.py
touch tests/features/__init__.py
touch tests/features/users/__init__.py

touch .env.example .gitignore pyproject.toml
```

Final layout:
```
my-api/
├── app/
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py         # [PG] [MONGO]
│   │   ├── security.py         # [JWT] [OAUTH] [APIKEY]
│   │   └── logging.py
│   ├── shared/
│   │   ├── base_model.py       # [PG] [MONGO]
│   │   ├── pagination.py
│   │   ├── exceptions.py
│   │   └── dependencies.py
│   └── features/
│       └── users/
│           ├── __init__.py
│           ├── model.py
│           ├── schema.py
│           ├── router.py
│           ├── service.py
│           └── repository.py
├── migrations/                 # [PG]
├── tests/
│   ├── conftest.py
│   └── features/users/
├── .env.example
├── .gitignore
├── pyproject.toml
├── Dockerfile                  # [DOCKER]
└── docker-compose.yml          # [DOCKER] not Railway/Render
```

### [B] Microservice

```bash
mkdir -p app tests

touch app/__init__.py app/main.py app/config.py
touch app/database.py    # [PG] [MONGO]
touch app/security.py    # [JWT] [APIKEY]
touch app/models.py app/schemas.py app/router.py
touch app/service.py app/repository.py
touch app/exceptions.py

touch tests/__init__.py tests/conftest.py
touch .env.example .gitignore pyproject.toml
```

---

## Step 3 — pyproject.toml

```toml
[project]
name = "my-api"
version = "0.1.0"
requires-python = ">=3.13"

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]
ignore = ["E501"]

[tool.mypy]
python_version = "3.13"
strict = true
ignore_missing_imports = true

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff.format]
quote-style = "double"
```

Add to `.gitignore`:
```
.venv/
__pycache__/
*.pyc
.env
.ruff_cache/
.mypy_cache/
dist/
```

---

## Step 4 — core/config.py (Pydantic Settings — always)

```python
from functools import lru_cache
from pydantic import PostgresDsn, RedisDsn, field_validator  # adjust imports per Q2
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # App
    app_name: str = "My API"
    debug: bool = False
    environment: str = "development"  # development | staging | production

    # [PG] PostgreSQL
    database_url: PostgresDsn

    # [REDIS]
    redis_url: RedisDsn = "redis://localhost:6379/0"  # type: ignore[assignment]

    # [MONGO]
    mongodb_url: str
    mongodb_db: str

    # [JWT]
    secret_key: str                    # generate: openssl rand -hex 32
    algorithm: str = "HS256"  # first-party example; fixed verifier allowlist
    jwt_issuer: str
    jwt_audience: str
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # [APIKEY]
    api_key_header: str = "X-API-Key"
    # Resolve approved key records via the credential repository.

    # [TENANT]
    tenant_header: str = "X-Tenant-ID"

    # [JWT] This profile requires a generated 32-byte hex secret.
    @field_validator("secret_key")
    @classmethod
    def validate_secret(cls, v: str) -> str:
        import re
        if not re.fullmatch(r"[0-9a-fA-F]{64}", v) or len(set(v)) == 1:
            raise ValueError("Supply a generated signing secret")
        return v

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"environment must be one of {allowed}")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
```

**Rule:** Never call `os.environ.get()` anywhere in the codebase. Always import `settings` from this module.

Add to `.env.example` (keep `.env` gitignored):
```bash
# App
DEBUG=false
ENVIRONMENT=development

# [PG]
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/mydb

# [REDIS]
REDIS_URL=redis://localhost:6379/0

# [MONGO]
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB=mydb

# [JWT]
SECRET_KEY=  # supply 32 random bytes as hex through the secret manager
ALGORITHM=HS256
JWT_ISSUER=https://api.example.invalid
JWT_AUDIENCE=my-api
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# [APIKEY]
API_KEY_HEADER=X-API-Key
```

---

## Step 5 — Database setup

### [PG] PostgreSQL — app/core/database.py

```python
from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.core.config import settings

engine = create_async_engine(
    str(settings.database_url),
    pool_size=10,
    max_overflow=20,
    echo=settings.debug,
)

AsyncSessionFactory = async_sessionmaker(
    engine,
    expire_on_commit=False,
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
```

### [PG] shared/base_model.py

```python
import uuid
from datetime import datetime
from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class BaseModel(Base, TimestampMixin):
    __abstract__ = True

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4, index=True
    )
```

**Rule:** Every SQLAlchemy model inherits `BaseModel`. Never define `id`, `created_at`, or `updated_at` on individual models.

### [MONGO] MongoDB — app/core/database.py

```python
from pymongo import AsyncMongoClient
from beanie import init_beanie
from app.core.config import settings

_client: AsyncMongoClient | None = None


async def connect_db(document_models: list) -> None:
    global _client
    _client = AsyncMongoClient(settings.mongodb_url)
    await init_beanie(
        database=_client[settings.mongodb_db],
        document_models=document_models,
    )


async def close_db() -> None:
    if _client:
        await _client.close()
```

### [REDIS] Redis client — app/core/database.py (add to existing or new file)

```python
import redis.asyncio as aioredis
from app.core.config import settings

redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global redis
    if redis is None:
        redis = aioredis.from_url(str(settings.redis_url), decode_responses=True)
    return redis


async def close_redis() -> None:
    if redis:
        await redis.aclose()
```

---

## Step 6 — Alembic init [PG only]

```bash
uv run alembic init migrations
```

Edit `alembic.ini` — set `sqlalchemy.url` to use env var:
```ini
sqlalchemy.url = %(DATABASE_URL)s
```

Replace `migrations/env.py` with:
```python
import asyncio
from logging.config import fileConfig
from sqlalchemy.ext.asyncio import async_engine_from_config
from sqlalchemy import pool
from alembic import context
from app.core.config import settings
from app.shared.base_model import Base

# Import all models here so Alembic can detect them
from app.features.users.model import User  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", str(settings.database_url))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

**Rule:** Every new model must be imported in `migrations/env.py` before running `alembic revision --autogenerate`.

---

## Step 7 — Auth scaffold

### [JWT] core/security.py

Read [authentication.md](authentication.md) and use its canonical security utilities, session-family model and token contract. Install PyJWT and pwdlib with Argon2id, configure issuer/audience and strong secrets, and implement durable session lifecycle before exposing login. Do not scaffold a second incompatible token helper or advertise a password OAuth grant. The first feature uses the canonical decoder, which returns validated claims rather than a string.

---

### [APIKEY] core/security.py

Use the [API-key verifier](authentication.md) with an authoritative key record, expiration, revocation and operation-specific access. Return a principal with scoped permissions. Never return the raw credential or embed it in application settings.

## Step 8 — main.py (app factory + lifespan)

### [A] [C] Monolith

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import configure_logging

# [PG]
from app.core.database import engine

# [MONGO]
# from app.core.database import connect_db, close_db

# [REDIS]
# from app.core.database import close_redis

# Import users_router only after the checks in Step 9.


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    configure_logging(settings.debug)

    # [MONGO]
    # from app.features.users.model import User
    # await connect_db(document_models=[User])

    # [REDIS]
    # (redis client is lazy-initialised on first use)

    yield

    # Shutdown
    # [PG]
    await engine.dispose()

    # [MONGO]
    # await close_db()

    # [REDIS]
    # await close_redis()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=(
            ["http://localhost:3000", "http://localhost:5173"]
            if settings.debug
            else ["https://yourdomain.com"]
        ),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    # [VER] versioned platform API — prefix every router:
    # Once protected, mount a router that owns /users with only the version prefix.
    # app.include_router(users_router, prefix="/api/v1")

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "environment": settings.environment}

    return app


app = create_app()
```

### [A] [C] core/logging.py

```python
import logging
import sys


def configure_logging(debug: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stdout,
    )
```

### [B] Microservice — app/main.py

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config import settings
from app.router import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
```

---

## Step 9 — First feature scaffold: users

Adapt the following boundaries to the chosen project. The organization directory and login identity can have different lifecycles.

### app/shared/dependencies.py

Use the function-scoped DbSession alias from [dependency-injection.md](dependency-injection.md) and its authoritative session verification contract. Do not create a second token-only authentication dependency. Define CurrentUser only after implementing session ownership, expiry, revocation, user status and authorization-version checks. The setup scaffold must not expose protected endpoints before this is implemented and tested.

---

### Tenant directory model, schemas and operations [PG]

Keep global identities separate from tenant directory entries. Choose uniqueness rules explicitly. For shared identities, enforce unique membership on (tenant_id, user_id) and never return personal fields from a different membership. Use [identity utilities](authentication.md) for sign-in. Require an active verified session, membership and a permission for the specific operation.

```python
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: str = Field(min_length=1, max_length=120)
    expected_version: int = Field(ge=1)

class UserResponse(BaseModel):
    id: UUID
    full_name: str
    version: int

async def get_directory_entry(db, grant, user_id: UUID) -> UserResponse:
    # DirectoryEntry is the tenant-owned membership model. This grant allows
    # tenant-wide directory reads. Add an owner predicate for self-only access.
    row = (await db.execute(
        select(DirectoryEntry.user_id.label("id"), DirectoryEntry.full_name,
               DirectoryEntry.version).where(
            DirectoryEntry.tenant_id == grant.tenant_id,
            DirectoryEntry.user_id == user_id,
            DirectoryEntry.active.is_(True),
        )
    )).mappings().one_or_none()
    if row is None:
        raise NotFoundError("user_not_found", "User not found")
    return UserResponse.model_validate(row)
```

For a write, the service resolves the actor's current edit grant in the transaction and uses the [scoped mutation and pagination examples](crud-patterns.md). Update only full_name, increment the stored version and include expected_version in the predicate. Apply the same scope to totals, exports and caches. Treat a zero-row update as a missing record or an authorized conflict per policy. Keep role changes and credential actions in separate authenticated flows. Enforce uniqueness in the database and handle only the intended named constraint. For external registration avoid account enumeration.

### app/features/users/router.py

User management is private by default. Do not register these endpoints until the authoritative principal dependency and operation-specific authorization service are implemented. Use explicit permissions (users:list, users:read, users:create, users:update), enforce tenant and object scope in every query and restrict writable/returned fields. Registration is a separate explicitly enabled flow, never an implicit public administrative create route. The service must enforce authorization as well as the route boundary; do not accept caller-supplied tenant or role as authority.

Implement the contract in [authorization](../skills/authorization/SKILL.md), then verify anonymous requests, denied roles, cross-tenant IDs, mass assignment and privilege changes. The runnable teaching example in the repository demonstrates a narrower resource-ownership boundary, not a production identity service.

---

Export the router only after the policy and tests above exist. Keep an unfinished feature unmounted.

## Step 10 — Deployment files

### [DOCKER] Dockerfile (multi-stage)

```dockerfile
FROM python:3.13-slim AS builder
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:3.13-slim AS runner
WORKDIR /app
RUN addgroup --system app && adduser --system --group app
COPY --from=builder /app/.venv /app/.venv
COPY app/ ./app/
ENV PATH="/app/.venv/bin:$PATH"
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

Note for Railway/Render: skip docker-compose. They provision databases via dashboard — use their `DATABASE_URL` env var directly.

### [DOCKER] docker-compose.yml (local dev only)

```yaml
services:
  api:
    build: .
    ports:
      - "8000:8000"
    env_file: .env
    depends_on:
      db:
        condition: service_healthy
      # [REDIS]
      redis:
        condition: service_healthy

  db:   # [PG]
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
      POSTGRES_DB: mydb
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U user -d mydb"]
      interval: 5s
      timeout: 5s
      retries: 5

  redis:   # [REDIS]
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  postgres_data:
```

### [SERVERLESS] mangum adapter

```python
# Add to app/main.py
from mangum import Mangum
app = create_app()
handler = Mangum(app)  # AWS Lambda entrypoint
```

```bash
uv add mangum
```

---

## Step 11 — Verification checkpoint

Run these in order. All must pass before marking setup complete.

```bash
# 1. Lint + type check
uv run ruff check app/
uv run mypy app/

# 2. Start dev server
uv run uvicorn app.main:app --reload

# 3. Confirm /docs loads
# Open http://localhost:8000/docs in browser — should show FastAPI Swagger UI

# 4. Health check
curl http://localhost:8000/health
# Expected: {"status":"ok","environment":"development"}

# [PG] 5. Run migrations
uv run alembic upgrade head
# Expected: no errors, users table created

# 6. Use the guarded API tests below. Never assume an anonymous admin create is allowed.

# 7. Run tests
uv run pytest
# Expected: passed (0 failures)
```

**Checkpoint:** Health and applicable migrations pass. An unfinished directory is unmounted. Once enabled, verify 401 anonymously, denial without the grant, a successful authorized request and safe fields.

---

## Checklist

Before marking setup complete:

- [ ] `uv run ruff check app/` — zero errors
- [ ] `uv run mypy app/` — zero errors (strict mode)
- [ ] `/health` endpoint returns `{"status": "ok"}`
- [ ] `/docs` Swagger UI loads and shows all endpoints
- [ ] `[PG]` `alembic upgrade head` runs with no errors
- [ ] `[PG]` Intended identity and membership tables verified against reviewed migrations
- [ ] Directory writes reject anonymous and foreign requests. Responses omit `hashed_password` and private fields.
- [ ] `.env` is in `.gitignore`, `.env.example` is committed
- [ ] `settings.secret_key` fails startup if env var missing
- [ ] `[DOCKER]` `docker compose up` starts API, DB, Redis healthy
- [ ] `uv run pytest` — all tests pass

## Production setup gate

The scaffold is not production-ready until authentication, session revocation and tenant authorization are implemented. Use FastAPI ≥0.121.0 for function-scoped yield dependencies and commit writes before HTTP success; use separate streaming/read dependencies. For older versions, explicitly own the transaction in the service before returning. Use a verified supported runtime, lock dependencies and pin container images by reviewed version/digest; treat fixed sample tags as examples. Validate enabled settings only, reject placeholder secrets at startup, and separate migrations and runtime DB identities. PyMongo Async replaces deprecated Motor; verify installed Beanie compatibility. [FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/), [MongoDB migration](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/).
