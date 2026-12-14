# FastAPI — Dependency Injection

Prescriptive patterns for FastAPI `Depends()`. Every dependency in this project follows these rules — no exceptions.

---

## Intake — ask the user before starting

**Q1 — Database in use?**
> "Are you using PostgreSQL (SQLAlchemy async), MongoDB (Beanie), or no database?"

- PostgreSQL → use `[PG]` tags
- MongoDB → use `[MONGO]` tags
- None → skip all `[PG]` / `[MONGO]` steps

**Q2 — Authentication type?**
> "JWT, API key, or no auth?"

- JWT → use `[JWT]` tags
- API key → use `[APIKEY]` tags
- None → skip all auth dependency steps

**Q3 — Multi-tenancy?**
> "Does the app isolate data per tenant/organisation?"

- Yes → use `[TENANT]` tags
- No → skip `[TENANT]` steps

---

## Part 1 — Depends() fundamentals

### Sync vs async

```python
from fastapi import Depends

# Use sync when: no I/O, pure computation
def get_settings() -> Settings:
    return settings  # already cached via lru_cache

# Use async when: DB query, HTTP call, Redis, any I/O
async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    ...
```

**Rule:** If the dependency touches I/O, make it `async def`. Sync deps run in a threadpool — if they block, they degrade the event loop.

### Dependencies with yield — resource lifecycle

```python
from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session          # ← everything before yield is setup
            await session.commit() # ← only commits if no exception
        except Exception:
            await session.rollback()
            raise
        # ← everything after yield is teardown (runs after response sent)
```

**Rule:** Always use `yield`-based deps for resources that need cleanup (DB sessions, file handles, HTTP clients). Never manage these manually in route handlers.

### Class-based dependencies — stateful and configurable

```python
from fastapi import Query

class PaginationParams:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Page number"),
        page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size


# Usage — FastAPI instantiates PaginationParams automatically
@router.get("/")
async def list_items(pagination: Annotated[PaginationParams, Depends()]):
    return await service.list(pagination.page, pagination.page_size)
```

### Dependency caching within a request

```python
# Default: use_cache=True — same instance reused across the request
async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    ...

# Two routes both depend on get_current_user — only ONE DB query per request
@router.get("/me")
async def get_me(user: Annotated[User, Depends(get_current_user)]):
    ...

@router.get("/me/posts")
async def get_my_posts(user: Annotated[User, Depends(get_current_user)]):
    # Same user object from cache — no second DB hit
    ...

# Opt out: use_cache=False when you need a fresh call each time
Depends(get_current_user, use_cache=False)
```

### Security() vs Depends()

```python
from fastapi import Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader

bearer_scheme = HTTPBearer()
api_key_header = APIKeyHeader(name="X-API-Key")

# Use Security() for security schemes — shows in OpenAPI /docs with lock icon
# Use Depends() for everything else

# [JWT] — Security() shows the Bearer token input in /docs
async def get_current_user(credentials: HTTPAuthorizationCredentials = Security(bearer_scheme)) -> User:
    ...

# [APIKEY] — Security() shows the API key input in /docs
async def verify_api_key(key: str = Security(api_key_header)) -> str:
    ...
```

---

## Part 2 — Database session dependency [PG]

### The canonical pattern

```python
# app/shared/dependencies.py
from typing import Annotated
from collections.abc import AsyncGenerator
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionFactory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Always use this Annotated alias — never raw Depends(get_db, scope="function")
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
```

Usage in every router:

```python
# app/features/users/router.py
from app.shared.dependencies import DbSession

@router.get("/{user_id}")
async def get_user(user_id: uuid.UUID, db: DbSession):
    ...
```

**Why `expire_on_commit=False` matters:** SQLAlchemy expires all attributes after `commit()` by default. In async code, accessing an expired attribute causes an implicit sync I/O call, which raises `MissingGreenlet`. Setting `expire_on_commit=False` in `async_sessionmaker` prevents this — objects remain usable after the session commits.

### [MONGO] MongoDB session equivalent

```python
from beanie import Document

# No session needed — Beanie manages connections globally after init_beanie()
# Just use Document methods directly in service layer:
# await User.find_one(User.email == email)
# await user.save()
```

---

## Part 3 — Auth dependency chain [JWT]

Build the chain so each layer does exactly one thing:

```
oauth2_scheme (extracts token string)
    ↓
decode_token (validates JWT signature + expiry)
    ↓
get_current_user (loads User from DB)
    ↓
get_current_active_user (checks user.is_active)
    ↓
require_role("admin") (checks user.role)
```

```python
# app/shared/dependencies.py (continued — DbSession defined earlier in this file)
import uuid
from typing import Annotated
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import decode_token
from app.features.users.model import User, UserRole
from app.features.users.repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)],
    db: DbSession,
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = decode_token(credentials.credentials)["sub"]  # raises 401 on invalid/expired token
    repo = UserRepository(db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_active_user(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )
    return user


def require_role(*roles: UserRole):
    """Dependency factory — call with required roles, returns a dependency."""
    async def _check_role(
        user: Annotated[User, Depends(get_current_active_user)],
    ) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {[r.value for r in roles]}",
            )
        return user
    return _check_role


async def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)],
    db: DbSession,
) -> User | None:
    """Returns User if authenticated, None if not. Never raises 401."""
    if credentials is None:
        return None
    try:
        user_id = decode_token(credentials.credentials)["sub"]
        repo = UserRepository(db)
        user = await repo.get_by_id(uuid.UUID(user_id))
        return user if user is not None and user.is_active else None
    except HTTPException:
        return None


# Annotated aliases — use these in routers, never the raw Depends
CurrentUser = Annotated[User, Depends(get_current_active_user)]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
OptionalCurrentUser = Annotated[User | None, Depends(get_optional_user)]
```

Usage:

```python
@router.get("/me")
async def get_me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)

@router.delete("/{user_id}")
async def delete_user(user_id: uuid.UUID, admin: AdminUser, db: DbSession):
    ...

@router.get("/feed")
async def get_feed(user: OptionalCurrentUser):
    # Public feed, but personalised if logged in
    ...
```

---

## Part 4 — Service dependencies

Inject repositories into services, services into routers via `Depends`. Never instantiate services directly in route handlers.

```python
# app/features/users/router.py
from typing import Annotated
from fastapi import Depends
from app.shared.dependencies import DbSession
from app.features.users.repository import UserRepository
from app.features.users.service import UserService


def get_user_service(db: DbSession) -> UserService:
    return UserService(UserRepository(db))


ServiceDep = Annotated[UserService, Depends(get_user_service)]


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: uuid.UUID, service: ServiceDep):
    return await service.get_user(user_id)
```

**Rule:** `get_user_service` takes `DbSession` (not raw `AsyncSession`) so the session lifecycle is managed by `get_db`. The service never touches the session directly — it only calls repository methods.

---

## Part 5 — Common shared dependencies

```python
# app/shared/dependencies.py (additions)
import uuid
from fastapi import Header, Query, Request


class PaginationParams:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Page number (1-indexed)"),
        page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size


Pagination = Annotated[PaginationParams, Depends()]


async def get_request_id(
    x_request_id: Annotated[str | None, Header(alias="X-Request-ID")] = None,
) -> str:
    """Returns existing X-Request-ID header or generates a new UUID."""
    return x_request_id or str(uuid.uuid4())


RequestId = Annotated[str, Depends(get_request_id)]
```

### [TENANT] Tenant dependency

```python
async def get_tenant_id(
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
) -> str:
    if not x_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Tenant-ID header is required",
        )
    return x_tenant_id


TenantId = Annotated[str, Depends(get_tenant_id)]

# Add to every router that needs tenant isolation:
@router.get("/", dependencies=[Depends(get_tenant_id)])
async def list_items(tenant_id: TenantId, service: ServiceDep):
    return await service.list(tenant_id=tenant_id)
```

---

## Part 6 — Testing dependencies

### Override for test DB session

```python
# tests/conftest.py
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.main import create_app
from app.shared.dependencies import get_db

TEST_DATABASE_URL = "postgresql+asyncpg://user:password@localhost:5432/testdb"
test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionFactory = async_sessionmaker(test_engine, expire_on_commit=False)


async def get_test_db():
    async with TestSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest.fixture
async def client():
    app = create_app()
    app.dependency_overrides[get_db] = get_test_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()  # always clear after test
```

### Override for authenticated routes

```python
# tests/conftest.py (additions)
from app.shared.dependencies import get_current_active_user
from app.features.users.model import User, UserRole
import uuid


def make_user_override(role: UserRole = UserRole.USER):
    """Factory: returns a dependency that injects a fake user."""
    fake_user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        full_name="Test User",
        hashed_password="irrelevant",
        is_active=True,
        role=role,
    )
    async def _override() -> User:
        return fake_user
    return _override


@pytest.fixture
def auth_client(client):
    """Client with a regular user injected."""
    app = client.app
    app.dependency_overrides[get_current_active_user] = make_user_override()
    yield client
    # get_db override cleared by the client fixture


@pytest.fixture
def admin_client(client):
    """Client with an admin user injected."""
    app = client.app
    app.dependency_overrides[get_current_active_user] = make_user_override(UserRole.ADMIN)
    yield client
```

---

## Anti-patterns

```python
# WRONG — calling get_db() directly
@router.get("/{id}")
async def get_item(item_id: uuid.UUID):
    async for db in get_db():      # never do this
        ...

# RIGHT
@router.get("/{id}")
async def get_item(item_id: uuid.UUID, db: DbSession):
    ...

# WRONG — DB query inside a Depends
async def get_current_user_with_posts(db: DbSession) -> User:
    user = await repo.get_by_id(...)
    posts = await post_repo.list_by_user(user.id)  # belongs in service, not dep
    user.posts = posts
    return user

# WRONG — raw Depends() without Annotated alias
@router.get("/me")
async def get_me(user: User = Depends(get_current_active_user)):  # unreadable at scale
    ...

# RIGHT
@router.get("/me")
async def get_me(user: CurrentUser) -> UserResponse:
    ...
```

---

## Checklist

- [ ] `DbSession` alias used everywhere — no raw `Depends(get_db, scope="function")` in routers
- [ ] All auth deps use `Security()` not `Depends()` for security schemes
- [ ] `require_role()` factory used for RBAC — no inline role checks in routes
- [ ] `PaginationParams` class used for all list endpoints
- [ ] Test fixtures use `dependency_overrides` — no monkeypatching
- [ ] `app.dependency_overrides.clear()` called after every test
- [ ] No I/O inside sync dependencies
- [ ] `expire_on_commit=False` set on `AsyncSessionFactory`
- [ ] `[TENANT]` `TenantId` dep on every multi-tenant route

## Transaction and authorization gate

FastAPI ≥0.121.0 supports function-scoped yield dependencies; default request scope may execute cleanup after HTTP success. Use the function-scoped DbSession alias for writes that commit on cleanup, or commit in a service-owned unit of work before returning. Do not mix ownership. Use a separate read/streaming session if the response iterator needs database access; do not hold a request transaction open during network streaming. Test commit failures and rollback, including constraint errors at commit time, and verify the client never sees a false success. An auth dependency must also validate the authoritative session and authorization version when required; the simple bearer decoder is only a cryptographic check. Do not pass sessions into concurrent tasks. [FastAPI yield dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/).
