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

## Step 1 — Choose a compatible test runner

Use the existing pytest async mode. For an asyncio-only project, pytest-asyncio auto mode and function-scoped fixtures are a simple starting point. For mixed async backends, use explicit markers and matching fixture decorators. Add pytest-cov when using --cov. The HTTP examples here assume compatible httpx and ASGITransport versions. Check the actual locked Starlette client and ASGI lifespan support.

## Step 2 — Provision a disposable database [PG]

Use an isolated CI service or disposable container with a role that has no access to any shared data. Inject TEST_DATABASE_URL explicitly. Never derive it by modifying an application URL. Before importing the app, point its configured database, queues, cache and outbound services at isolated substitutes. Run reviewed migrations using the isolated migration role. Fail if the expected database identity or role differs. Do not permit fallback to local developer settings.

## Step 3 — Per-test transaction and request sessions [PG]

This local profile assumes a disposable loopback asyncpg service with a dedicated test role. Keep the host, role and database checks aligned with the provisioner. Use the actual get_db object imported by the app. This fixture supports sequential requests, including application-level commit and rollback. It cannot reproduce concurrent connections or failures deferred until a real commit.

```python
# tests/conftest.py
import os
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

@pytest.fixture
async def sessions():
    url = make_url(os.environ["TEST_DATABASE_URL"])
    if (url.drivername != "postgresql+asyncpg" or url.host != "127.0.0.1"
            or url.database != "test_mydb" or url.username != "test_app" or url.query):
        raise RuntimeError("Expected isolated test database")
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                actual = (await conn.execute(
                    text("SELECT current_database(), current_user")
                )).one()
                if tuple(actual) != ("test_mydb", "test_app"):
                    raise RuntimeError("Unexpected database identity")
                yield async_sessionmaker(conn, expire_on_commit=False,
                                         join_transaction_mode="create_savepoint")
            finally:
                if outer.is_active:
                    await outer.rollback()
    finally:
        await engine.dispose()
```

Use a fresh session per request. This example assumes a function-scoped committing dependency and a project-supplied isolated_app fixture that constructs the application with isolated settings. ASGITransport alone does not run startup or shutdown. Where needed, wrap the client in the project's lifespan manager after installing overrides.

```python
import pytest
from httpx import ASGITransport, AsyncClient
from app.core.database import get_db

@pytest.fixture
async def client(isolated_app, sessions):
    async def override_get_db():
        async with sessions.begin() as db:
            yield db

    original = isolated_app.dependency_overrides.copy()
    isolated_app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=isolated_app),
                               base_url="http://test") as ac:
            yield ac
    finally:
        isolated_app.dependency_overrides.clear()
        isolated_app.dependency_overrides.update(original)
```

For concurrency, deferred constraints, outbox visibility and revocation use a separate disposable database, actual commits and independent sessions. Verify results from a new connection. For Redis use a disposable instance or a unique per-run namespace. Clean up only keys created by this test. Use fakeredis only where its semantics match and verify critical behavior against Redis.

## Steps 4–6 — Factories, identity and service tests

Build synthetic identities through a project factory. Seed an active subject, session, membership, tenant and scoped permissions using the test session factory. Commit the seed savepoint before the request. For the first-party JWT example issue `create_access_token(str(user.id), str(session.id))` with test-only settings. Use the real verification dependency for authentication tests. Independently exercise missing session, expired, revoked, disabled user and permission change.

Test pure transition rules without infrastructure. For repository behavior exercise real constraints. Verify a late failure rolls back **all** writes, including any outbox row. Trigger a duplicate on the intended constraint and a distinct unexpected integrity error. Only the former maps to the documented conflict.

## Steps 7–8 — Directory integration and validation

Adapt these examples to the project's routes. The seeded directory has exactly two visible entries and one foreign entry. The editor and viewer fixtures contain real authenticated headers for the same tenant. The editor has update permission. The read-only viewer does not. The foreign_id fixture belongs to the other tenant.

```python
import pytest

async def test_private_directory(client, editor, viewer, foreign_id):
    path = "/api/v1/users/"
    assert (await client.get(path)).status_code == 401
    response = await client.get(path, headers=editor)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert all(set(item) <= {"id", "full_name", "version"} for item in data["items"])
    assert (await client.get(path + str(foreign_id), headers=editor)).status_code == 404
    own = data["items"][0]
    body = {"full_name": "New name", "expected_version": own["version"]}
    target = path + str(own["id"])
    assert (await client.patch(target, headers=viewer, json=body)).status_code == 403
    assert (await client.patch(target, headers=editor, json=body)).status_code == 200
    assert (await client.patch(target, headers=editor, json=body)).status_code == 409

@pytest.mark.parametrize("extra", [{"role": "admin"}, {"tenant_id": "foreign"},
                                    {"full_name": " "}, {"expected_version": 0}])
async def test_invalid_patch(client, editor, own_id, extra):
    body = {"full_name": "New name", "expected_version": 1, **extra}
    result = await client.patch(f"/api/v1/users/{own_id}", headers=editor, json=body)
    assert result.status_code == 422
```

Also verify denied requests leave rows, audit policy and cache visibility in the expected state. Test public registration separately only when enabled.

## Step 9 — Mocking external HTTP APIs [EXT_API]

```python
# tests/features/notifications/test_email.py
import httpx
import pytest
import respx

from app.features.notifications.service import NotificationService


@respx.mock
async def test_send_welcome_email_calls_sendgrid():
    mock_route = respx.post("https://api.sendgrid.com/v3/mail/send").mock(
        return_value=httpx.Response(202)
    )

    service = NotificationService()
    await service.send_welcome_email("user@example.com", "Alice")

    assert mock_route.called
    assert mock_route.call_count == 1


@respx.mock
async def test_send_welcome_email_raises_on_provider_failure():
    respx.post("https://api.sendgrid.com/v3/mail/send").mock(
        return_value=httpx.Response(500)
    )

    service = NotificationService()

    with pytest.raises(httpx.HTTPStatusError):  # or the documented domain error
        await service.send_welcome_email("user@example.com", "Alice")
```

---

## Step 10 — Worker tests

Call the handler with a synthetic operation ID and session factory. Exercise duplicate delivery before and after acknowledgement, bounded retries, uncertain external outcomes and lease loss. Use a disposable broker for delivery semantics. A direct call cannot prove redelivery.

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
| Async tests silently skipped | `asyncio_mode = "auto"` in pyproject.toml |
| Mocking `AsyncSession` or `SQLAlchemy` | Use a real test DB, roll back per test |
| Sharing DB state between tests | Rollback transaction after each test |
| `scope="session"` on `db_session` | `scope="function"` — fresh transaction per test |
| Testing internal method calls | Test HTTP responses and DB state |
| `pytest.fixture` without `async` for async fixtures | `async def` fixtures with `asyncio_mode = "auto"` |
| Hardcoded user IDs in test data | `UserFactory` with generated UUIDs |

---

## Checklist

- [ ] Async runner executes tests with the intended loop scope
- [ ] `[PG]` Test DB separate from development DB
- [ ] `[PG]` Each test rolls back via nested transaction — no test pollution
- [ ] `[PG]` Reviewed migrations run in an isolated service
- [ ] `app.dependency_overrides[get_db]` wired in `client` fixture
- [ ] Synthetic per-test records have deterministic visibility
- [ ] Auth headers helper used for protected route tests
- [ ] `hashed_password` asserted absent from all API responses
- [ ] `[EXT_API]` All external HTTP calls mocked with `respx`
- [ ] `[REDIS_MOCK]` Redis operations use `fakeredis` in unit/integration tests
- [ ] Project coverage target enforced alongside critical behavior
- [ ] `uv run pytest` — all tests pass

## High-risk verification gate

Test the real migration path on an empty and representative upgraded database, not just metadata.create_all. Use isolated PostgreSQL/Redis via Testcontainers or CI services; simulate commit failure, concurrent refresh replay, cross-tenant access, duplicate webhooks, outbox lease recovery and cache failure. Use property-based tests for invariants and contract tests for OpenAPI compatibility. Avoid shared sessions in concurrent tests. Exercise backup/restore and rollback in an isolated environment. Coverage thresholds supplement, not replace, risk-based evidence.
