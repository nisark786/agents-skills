# FastAPI — Project Setup

Prescriptive scaffold for a production FastAPI backend. Run the **Intake** first — answers drive every conditional step below.

---

## Intake — ask the user these questions before starting

Ask all 7 questions up front, record answers, then follow the steps below.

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
- No auth (internal service) → skip all auth steps

**Q4 — API versioning**
> "Do you need `/api/v1/` versioned routing from day one?"

- Yes → use `VER` tags
- No → skip `VER` tags

**Q5 — Background tasks**
> "Do you need background task processing?"

- Simple (fire-and-forget, no retries needed) → use `BG_SIMPLE` tags
- Robust (retries, scheduling, Redis-backed) → use `BG_ARQ` tags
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
uv add fastapi uvicorn[standard] pydantic pydantic-settings

# [PG] PostgreSQL
uv add sqlalchemy asyncpg alembic

# [REDIS] Redis
uv add redis

# [MONGO] MongoDB
uv add motor beanie

# [JWT] Auth
uv add python-jose[cryptography] passlib[bcrypt]

# [OAUTH] OAuth2
uv add authlib httpx

# [APIKEY] API key auth — no extra deps needed

# [BG_ARQ] ARQ task queue
uv add arq

# [BG_CELERY] Celery
uv add celery[redis] flower

# Dev dependencies — always
uv add --dev pytest pytest-asyncio httpx ruff mypy

# [PG] Dev: DB testing
uv add --dev pytest-asyncio anyio
```

**Checkpoint:** `uv run python -c "import fastapi; print(fastapi.__version__)"` prints a version.

---

## Step 2 — Folder structure

### [A] [C] Monolith / Platform API

Create this exact structure. Run each `mkdir` and `touch` command:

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
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # [APIKEY]
    api_key_header: str = "X-API-Key"
    api_key: str                        # generate: openssl rand -hex 32

    # [TENANT]
    tenant_header: str = "X-Tenant-ID"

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
SECRET_KEY=changeme-generate-with-openssl-rand-hex-32
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# [APIKEY]
API_KEY=changeme-generate-with-openssl-rand-hex-32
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
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.core.config import settings

_client: AsyncIOMotorClient | None = None


async def connect_db(document_models: list) -> None:
    global _client
    _client = AsyncIOMotorClient(settings.mongodb_url)
    await init_beanie(
        database=_client[settings.mongodb_db],
        document_models=document_models,
    )


async def close_db() -> None:
    if _client:
        _client.close()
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

```python
from datetime import UTC, datetime, timedelta
from typing import Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(subject: str | Any, expires_delta: timedelta | None = None) -> str:
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    return jwt.encode(
        {"sub": str(subject), "exp": expire, "type": "access"},
        settings.secret_key,
        algorithm=settings.algorithm,
    )


def create_refresh_token(subject: str | Any) -> str:
    expire = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    return jwt.encode(
        {"sub": str(subject), "exp": expire, "type": "refresh"},
        settings.secret_key,
        algorithm=settings.algorithm,
    )


def decode_token(token: str, token_type: str = "access") -> str:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        if payload.get("type") != token_type:
            raise credentials_exception
        sub: str | None = payload.get("sub")
        if sub is None:
            raise credentials_exception
        return sub
    except JWTError:
        raise credentials_exception
```

### [APIKEY] core/security.py

```python
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader
from app.core.config import settings

api_key_header = APIKeyHeader(name=settings.api_key_header, auto_error=False)


async def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    if api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing API key",
        )
    return api_key
```

---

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

from app.features.users.router import router as users_router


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
    # app.include_router(users_router, prefix="/api/v1/users", tags=["users"])
    app.include_router(users_router, prefix="/users", tags=["users"])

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

This demonstrates the Router → Service → Repository pattern that every feature follows.

### app/shared/dependencies.py

```python
from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

# [PG]
from app.core.database import get_db

# [JWT]
from fastapi.security import OAuth2PasswordBearer
from app.core.security import decode_token
from app.features.users.model import User
from app.features.users.repository import UserRepository

# [PG]
DbSession = Annotated[AsyncSession, Depends(get_db)]

# [JWT]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: DbSession,
):
    user_id = decode_token(token)
    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
```

### app/features/users/model.py [PG]

```python
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Boolean
from app.shared.base_model import BaseModel


class User(BaseModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # [TENANT]
    # tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
```

### app/features/users/schema.py

```python
import uuid
from datetime import datetime
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class UserUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserList(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int
```

**Rule:** `UserResponse` never includes `hashed_password` or other internal fields. The schema is the contract — the model is the persistence detail.

### app/features/users/repository.py [PG]

```python
import uuid
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.features.users.model import User


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, user_id: uuid.UUID | str) -> User | None:
        result = await self._db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self._db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def list(self, page: int = 1, page_size: int = 20) -> tuple[list[User], int]:
        offset = (page - 1) * page_size
        count_q = select(func.count()).select_from(User)
        total = (await self._db.execute(count_q)).scalar_one()
        result = await self._db.execute(select(User).offset(offset).limit(page_size))
        return result.scalars().all(), total

    async def create(self, **kwargs) -> User:
        user = User(**kwargs)
        self._db.add(user)
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def update(self, user: User, **kwargs) -> User:
        for key, value in kwargs.items():
            setattr(user, key, value)
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def delete(self, user: User) -> None:
        await self._db.delete(user)
        await self._db.flush()
```

### app/features/users/service.py

```python
import uuid
from fastapi import HTTPException, status
from app.features.users.repository import UserRepository
from app.features.users.schema import UserCreate, UserUpdate, UserResponse, UserList

# [JWT]
from app.core.security import hash_password


class UserService:
    def __init__(self, repo: UserRepository) -> None:
        self._repo = repo

    async def get_user(self, user_id: uuid.UUID) -> UserResponse:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return UserResponse.model_validate(user)

    async def list_users(self, page: int, page_size: int) -> UserList:
        users, total = await self._repo.list(page, page_size)
        return UserList(
            items=[UserResponse.model_validate(u) for u in users],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def create_user(self, data: UserCreate) -> UserResponse:
        existing = await self._repo.get_by_email(data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )
        user = await self._repo.create(
            email=data.email,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),  # [JWT]
        )
        return UserResponse.model_validate(user)

    async def update_user(self, user_id: uuid.UUID, data: UserUpdate) -> UserResponse:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        updated = await self._repo.update(user, **data.model_dump(exclude_none=True))
        return UserResponse.model_validate(updated)
```

### app/features/users/router.py

```python
import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.shared.dependencies import DbSession  # [PG]
from app.features.users.repository import UserRepository
from app.features.users.service import UserService
from app.features.users.schema import UserCreate, UserUpdate, UserResponse, UserList

router = APIRouter()


def get_service(db: DbSession) -> UserService:  # [PG]
    return UserService(UserRepository(db))


ServiceDep = Annotated[UserService, Depends(get_service)]


@router.get("/", response_model=UserList)
async def list_users(
    service: ServiceDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return await service.list_users(page, page_size)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: uuid.UUID, service: ServiceDep):
    return await service.get_user(user_id)


@router.post("/", response_model=UserResponse, status_code=201)
async def create_user(data: UserCreate, service: ServiceDep):
    return await service.create_user(data)


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(user_id: uuid.UUID, data: UserUpdate, service: ServiceDep):
    return await service.update_user(user_id, data)
```

### app/features/users/__init__.py

```python
from app.features.users.router import router  # noqa: F401
```

---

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

# [PG] 6. Create first user via /docs or curl
curl -X POST http://localhost:8000/users/ \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"secret","full_name":"Test User"}'
# Expected: 201 with user object, no hashed_password in response

# 7. Run tests
uv run pytest
# Expected: passed (0 failures)
```

**Checkpoint:** `/docs` loads, `/health` returns `ok`, migrations run, POST /users/ returns 201 with no password fields in response.

---

## Checklist

Before marking setup complete:

- [ ] `uv run ruff check app/` — zero errors
- [ ] `uv run mypy app/` — zero errors (strict mode)
- [ ] `/health` endpoint returns `{"status": "ok"}`
- [ ] `/docs` Swagger UI loads and shows all endpoints
- [ ] `[PG]` `alembic upgrade head` runs with no errors
- [ ] `[PG]` Users table created in database
- [ ] `POST /users/` returns 201 — `hashed_password` NOT in response
- [ ] `.env` is in `.gitignore`, `.env.example` is committed
- [ ] `settings.secret_key` fails startup if env var missing
- [ ] `[DOCKER]` `docker compose up` starts API, DB, Redis healthy
- [ ] `uv run pytest` — all tests pass
