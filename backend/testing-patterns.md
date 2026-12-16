# FastAPI — Testing Patterns

Prescriptive testing guide for FastAPI services. Run the **Intake** first — answers drive test infrastructure setup.

---

## Intake — inspect first

Resolve the following from project evidence. Ask only about consequential gaps. Skip irrelevant branches.

**Q1 — PostgreSQL?**
> "Does this service use PostgreSQL?"

- Yes → use `PG` tags (test DB, session fixtures, rollback per test)
- No → skip `PG` tags

**Q2 — Redis?**
> "Does this service use Redis?"

- Yes, real Redis in tests → use `REDIS_REAL` tags
- Yes, but mock it → use `REDIS_MOCK` tags
- No → skip all `REDIS_*` tags

**Q3 — External APIs?**
> "Does this service call external HTTP APIs (email, payment, etc.)?"

- Yes → use `EXT_API` tags (respx mock)
- No → skip `EXT_API` tags

---

## Testing philosophy

```
Unit        → service logic, pure functions, no DB, no HTTP
Integration → router + service + real test DB (never mock the DB)
E2E         → full HTTP flow via AsyncClient
```

**Rule:** Never mock SQLAlchemy. Always test against a real (test) database. A mocked DB gives false confidence and misses query bugs, N+1 issues, and constraint violations.

---

## Step 1 — Install test dependencies

```bash
uv add --dev pytest pytest-asyncio httpx factory-boy coverage

# [PG]
uv add --dev pytest-asyncio anyio

# [EXT_API]
uv add --dev respx

# [REDIS_MOCK]
uv add --dev fakeredis
```

Ensure `pyproject.toml` has:
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "session"
testpaths = ["tests"]
```

**Rule:** Never use `@pytest.mark.asyncio` on individual tests. Set `asyncio_mode = "auto"` once and all async tests run automatically.

---

## Step 2 — Test database setup [PG]

Create a dedicated test database before running tests:

```bash
# In your docker-compose.yml or locally:
createdb test_mydb
```

Add to `.env.test`:
```bash
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/test_mydb
SECRET_KEY=test-secret-key-not-for-production
```

---

## Step 3 — conftest.py

```python
# tests/conftest.py
import asyncio
import uuid
from datetime import UTC, datetime
from typing import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.database import get_db  # [PG]
from app.main import create_app
from app.shared.base_model import Base  # [PG]

# [PG]
TEST_DB_URL = str(settings.database_url).replace("/mydb", "/test_mydb")


# [PG] — Create tables once per test session, drop at end
@pytest.fixture(scope="session")
async def engine():
    _engine = create_async_engine(TEST_DB_URL, echo=False)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield _engine
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await _engine.dispose()


# [PG] — Each test gets its own transaction, rolled back after
@pytest.fixture
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    async with engine.connect() as conn:
        await conn.begin_nested()
        session_factory = async_sessionmaker(conn, expire_on_commit=False)
        session = session_factory()
        try:
            yield session
        finally:
            await session.close()
            await conn.rollback()


# HTTP client with DB override
@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    # [PG] Override the DB dependency so the app uses the test transaction
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# [REDIS_MOCK] Fake Redis that behaves like real Redis in-process
@pytest.fixture
def redis_mock():
    import fakeredis.aioredis
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


# [REDIS_REAL] Real Redis — requires Redis running on localhost
@pytest.fixture
async def redis_real():
    import redis.asyncio as aioredis
    r = aioredis.from_url("redis://localhost:6379/15", decode_responses=True)
    yield r
    await r.flushdb()
    await r.aclose()
```

---

## Step 4 — Factory pattern

```python
# tests/factories.py
import uuid
from datetime import UTC, datetime

import factory

from app.core.security import hash_password  # [JWT]
from app.features.users.model import User


class UserFactory(factory.Factory):
    class Meta:
        model = User

    id = factory.LazyFunction(uuid.uuid4)
    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = factory.Faker("name")
    hashed_password = factory.LazyFunction(lambda: hash_password("password123"))
    is_active = True
    is_superuser = False
    created_at = factory.LazyFunction(lambda: datetime.now(UTC))
    updated_at = factory.LazyFunction(lambda: datetime.now(UTC))


class SuperUserFactory(UserFactory):
    is_superuser = True
```

**To persist to DB in a test:**

```python
async def test_something(db_session):
    user = UserFactory.build()      # in-memory only, no DB
    db_session.add(user)
    await db_session.flush()        # write to DB within the test transaction
    # test code...
    # transaction rolls back automatically after test
```

---

## Step 5 — Auth helper

```python
# tests/helpers.py
from app.core.security import create_access_token
from app.features.users.model import User


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}
```

---

## Step 6 — Unit tests: service layer

Test business logic in isolation. No HTTP, no test client — call the service directly.

```python
# tests/features/users/test_service.py
import pytest

from app.features.users.repository import UserRepository
from app.features.users.schema import UserCreate
from app.features.users.service import UserService
from app.shared.exceptions import ConflictError, NotFoundError
from tests.factories import UserFactory


async def test_create_user_succeeds(db_session):
    repo = UserRepository(db_session)
    service = UserService(repo)
    data = UserCreate(email="a@b.com", password="pass123", full_name="Alice")

    result = await service.create_user(data)

    assert result.email == "a@b.com"
    assert result.full_name == "Alice"


async def test_create_user_raises_on_duplicate_email(db_session):
    repo = UserRepository(db_session)
    service = UserService(repo)
    data = UserCreate(email="dupe@b.com", password="pass123", full_name="Alice")

    await service.create_user(data)

    with pytest.raises(ConflictError):
        await service.create_user(data)


async def test_get_user_raises_404_for_missing(db_session):
    repo = UserRepository(db_session)
    service = UserService(repo)

    with pytest.raises(NotFoundError):
        import uuid
        await service.get_user(uuid.uuid4())
```

---

## Step 7 — Integration tests: router

Test full HTTP flow. Use the `client` fixture — it wires FastAPI + real DB in a single transaction.

```python
# tests/features/users/test_router.py
import pytest

from tests.factories import UserFactory
from tests.helpers import auth_headers


async def test_create_user_returns_201(client):
    response = await client.post("/users/", json={
        "email": "new@test.com",
        "password": "password123",
        "full_name": "New User",
    })

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "new@test.com"
    assert "hashed_password" not in data   # security: never leak


async def test_list_users_requires_auth(client):
    response = await client.get("/users/")
    assert response.status_code == 401


async def test_list_users_returns_paginated(client, db_session):
    users = [UserFactory.build() for _ in range(5)]
    for user in users:
        db_session.add(user)
    await db_session.flush()

    user = users[0]
    response = await client.get("/users/", headers=auth_headers(user))

    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 5
    assert len(data["items"]) <= 20


async def test_get_user_returns_404_for_missing(client, db_session):
    user = UserFactory.build()
    db_session.add(user)
    await db_session.flush()

    import uuid
    response = await client.get(
        f"/users/{uuid.uuid4()}",
        headers=auth_headers(user),
    )
    assert response.status_code == 404
```

---

## Step 8 — Parametrized validation tests

```python
import pytest


@pytest.mark.parametrize("payload,expected_status", [
    ({"email": "valid@example.com", "password": "pass123", "full_name": "X"}, 201),
    ({"email": "not-an-email",       "password": "pass123", "full_name": "X"}, 422),
    ({"email": "",                   "password": "pass123", "full_name": "X"}, 422),
    ({"email": "a@b.com",            "password": "",        "full_name": "X"}, 422),
    ({},                                                                        422),
])
async def test_create_user_validation(client, payload, expected_status):
    response = await client.post("/users/", json=payload)
    assert response.status_code == expected_status
```

---

## Step 9 — Mocking external HTTP APIs [EXT_API]

```python
# tests/features/notifications/test_email.py
import httpx
import respx

from app.features.notifications.service import NotificationService


@respx.mock
async def test_send_welcome_email_calls_sendgrid(db_session):
    mock_route = respx.post("https://api.sendgrid.com/v3/mail/send").mock(
        return_value=httpx.Response(202)
    )

    service = NotificationService()
    await service.send_welcome_email("user@example.com", "Alice")

    assert mock_route.called
    assert mock_route.call_count == 1


@respx.mock
async def test_send_welcome_email_raises_on_provider_failure(db_session):
    respx.post("https://api.sendgrid.com/v3/mail/send").mock(
        return_value=httpx.Response(500)
    )

    service = NotificationService()

    with pytest.raises(Exception):
        await service.send_welcome_email("user@example.com", "Alice")
```

---

## Step 10 — Testing background tasks [ARQ / BG]

Test ARQ jobs in isolation — call the job function directly without the queue:

```python
# tests/features/users/test_jobs.py
from app.features.users.jobs import send_verification_email_job


async def test_verification_email_job(db_session):
    # Call job function directly — bypass the queue
    await send_verification_email_job(
        ctx={"db": db_session},
        user_id=str(some_user_id),
    )
    # Assert side effects (email sent, DB updated, etc.)
```

---

## Step 11 — Coverage and CI configuration

```toml
# pyproject.toml
[tool.coverage.run]
source = ["app"]
omit = ["app/migrations/*", "tests/*"]

[tool.coverage.report]
fail_under = 80
show_missing = true
```

```bash
# Run with coverage
uv run pytest --cov=app --cov-report=term-missing

# CI: fail if coverage drops below 80%
uv run pytest --cov=app --cov-fail-under=80
```

---

## Anti-patterns

| Wrong | Right |
|-------|-------|
| `@pytest.mark.asyncio` on every test | `asyncio_mode = "auto"` in pyproject.toml |
| Mocking `AsyncSession` or `SQLAlchemy` | Use a real test DB, roll back per test |
| Sharing DB state between tests | Rollback transaction after each test |
| `scope="session"` on `db_session` | `scope="function"` — fresh transaction per test |
| Testing internal method calls | Test HTTP responses and DB state |
| `pytest.fixture` without `async` for async fixtures | `async def` fixtures with `asyncio_mode = "auto"` |
| Hardcoded user IDs in test data | `UserFactory` with generated UUIDs |

---

## Checklist

- [ ] `asyncio_mode = "auto"` set in `pyproject.toml`
- [ ] `[PG]` Test DB separate from development DB
- [ ] `[PG]` Each test rolls back via nested transaction — no test pollution
- [ ] `[PG]` `Base.metadata.create_all` runs in session-scoped fixture
- [ ] `app.dependency_overrides[get_db]` wired in `client` fixture
- [ ] `UserFactory.build()` used for in-memory test data
- [ ] Auth headers helper used for protected route tests
- [ ] `hashed_password` asserted absent from all API responses
- [ ] `[EXT_API]` All external HTTP calls mocked with `respx`
- [ ] `[REDIS_MOCK]` Redis operations use `fakeredis` in unit/integration tests
- [ ] Coverage ≥ 80% enforced in CI
- [ ] `uv run pytest` — all tests pass

## High-risk verification gate

Test the real migration path on an empty and representative upgraded database, not just metadata.create_all. Use isolated PostgreSQL/Redis via Testcontainers or CI services; simulate commit failure, concurrent refresh replay, cross-tenant access, duplicate webhooks, outbox lease recovery and cache failure. Use property-based tests for invariants and contract tests for OpenAPI compatibility. Avoid shared sessions in concurrent tests. Exercise backup/restore and rollback in an isolated environment. Coverage thresholds supplement, not replace, risk-based evidence.
